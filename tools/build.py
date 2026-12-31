#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# ///
"""Check, build or run a program that uses the library, on the seed and on Stage 3.

    tools/build.py check FILE...
    tools/build.py test FILE...
    tools/build.py build seed|stage3 FILE OUTPUT

The programs are optimised. `test` also runs each as the seed builds it without options, because
that one needs several times as much stack.

Each build gets a folder of its own outside the project, because the seed writes beside the
program. There the program is a package that depends on this one, so package.toml has to list
every module. Stage 3 gets the program and all of its modules as one file.
"""

import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CINCH = ROOT / ".work/cinch"
STAGE3 = CINCH / "build/bootstrap/stage3"
LIBRARY = CINCH / "packages/stdlib"
# As in upstream's tests of the library: a stack as small as a task's, and nothing leaked. The
# heap has room for the largest document under CINCH_RC_DEBUG, which reuses no memory.
SETTINGS = {
    "CINCH_STACK_SIZE": "8M",
    "CINCH_HEAP_LIMIT": "2G",
    "CINCH_LEAK_CHECK": "1",
}
# The limit for one program. No text takes much longer than its length calls for.
SECONDS = 120
PACKAGE = f"""
schema = 2
name = "test/program"
version = "0.1.0"
modules = [{{ path = "main.cinch" }}]

[dependencies]
"benswift/markdown" = {{ path = "{ROOT}" }}
"""


class BuildError(Exception):
    """What a compiler said about a program that it doesn't accept."""


def compilers() -> list[str]:
    """Stage 3 is only there if a shared toolchain is, because setup builds just the seed."""
    return ["seed", "stage3"] if (STAGE3 / "cinch").exists() else ["seed"]


def run(command: list[str | Path], folder: Path, **settings: str) -> None:
    # Stage 3 is a Cinch program too. CINCH_RC_DEBUG is for the programs that it builds, and with
    # it the compiler itself would run out of memory.
    settings = {"CINCH_RC_DEBUG": "0"} | settings
    done = subprocess.run(
        command,
        cwd=folder,
        env=os.environ | settings,
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode != 0:
        notes = [file.read_text() for file in folder.glob("*.diagnostics")]
        raise BuildError("\n".join([done.stdout, done.stderr, *notes]).strip())


def seed(task: str, entry: Path, folder: Path, optimised: bool = True) -> Path:
    (folder / "package.toml").write_text(PACKAGE)
    copy = folder / "main.cinch"
    shutil.copy(entry, copy)
    program = folder / "program"
    command = ["cinch", task, copy, *(["-o", str(program)] if task == "build" else [])]
    if task == "build" and optimised:
        # With CINCH_BASE_ARTIFACT=0, LLVM can inline the library.
        run([*command, "--opt-level", "3"], folder, CINCH_BASE_ARTIFACT="0")
    else:
        run(command, folder)
    return program


def packed_modules() -> set[str]:
    """The modules of the library that Stage 3 has in compiled form, in `base.cpk`."""
    data = (STAGE3 / "base.cpk").read_bytes()

    def section(at: int) -> bytes:
        start, length = struct.unpack_from("<II", data, at)
        return data[start : start + length]

    strings, rows = section(16), section(24)
    text = strings[struct.unpack_from("<I", strings)[0] * 8 + 4 :]
    spans = (struct.unpack_from("<II", rows, at) for at in range(0, len(rows), 36))
    return {text[start : start + length].decode() for start, length in spans}


def needed(text: str) -> set[str]:
    """The modules that a module imports, and those with the rules for its `deriving` clauses.

    workaround: plain-derive
    """
    clauses = re.findall(r"\bderiving \(([^)]*)\)", text)
    names = {name for clause in clauses for name in re.findall(r"\w+", clause)}
    rules = {re.sub(r"(?<=[a-z])(?=[A-Z])", "-", name).lower() for name in names}
    imported = re.findall(r"^import ([a-z0-9/-]+)", text, re.MULTILINE)
    return {*imported, *(f"meta/derive/{rule}" for rule in rules)}


def joined(entry: Path) -> str:
    """A program and the modules that it needs as one file, each after those that it needs.

    workaround: plain-library-import
    """
    packed = packed_modules()
    done: dict[str, str] = {}

    def add(name: str, file: Path) -> None:
        text = file.read_text()
        done[name] = ""  # until its place in the order is known
        for module in sorted(needed(text)):
            is_packed = module in packed and not module.startswith("meta/")
            places = [ROOT / "src"] if is_packed else [ROOT / "src", LIBRARY]
            files = (place / f"{module}.cinch" for place in places)
            found = next((file for file in files if file.is_file()), None)
            if found and module not in done:
                add(module, found)
        del done[name]
        done[name] = f"-- source: {name}.cinch\n{text}"

    add("main", entry)
    return "\n".join(done.values())


def stage3(task: str, entry: Path, folder: Path) -> Path:
    (folder / "joined.cinch").write_text(joined(entry))
    start = [STAGE3 / "cinch", "--interfaces", STAGE3 / "base.cpk"]
    if task == "check":
        run([*start, "--check-types", "joined.cinch", "check"], folder)
    else:
        objects = STAGE3 / "base-objects.json"
        runtime = re.search(r'"runtime_archive": *"([^"]+)"', objects.read_text())
        if not runtime:
            raise BuildError(f"{objects} names no runtime")
        clang = shutil.which("clang") or "clang"
        command = [*start, "--objects", objects, "build", "--clang", clang]
        run([*command, runtime[1], folder / "program", "joined.cinch"], folder)
    return folder / "program.exe"


MAKE = {
    "seed": seed,
    "seed without options": partial(seed, optimised=False),
    "stage3": stage3,
}


def build(compiler: str, entry: Path, output: Path) -> None:
    with tempfile.TemporaryDirectory(prefix="cinch-markdown.") as name:
        shutil.copy(MAKE[compiler]("build", entry.resolve(), Path(name)), output)


def tested(program: Path) -> None:
    try:
        done = subprocess.run(
            [program],
            env=os.environ | SETTINGS,
            capture_output=True,
            text=True,
            check=False,
            timeout=SECONDS,
        )
    except subprocess.TimeoutExpired:
        raise BuildError(f"took more than {SECONDS} s") from None
    if done.returncode != 0:
        report = [one for one in done.stdout.splitlines() if not one.startswith("ok ")]
        raise BuildError("\n".join([*report, done.stderr, f"status {done.returncode}"]))


def check(entries: list[Path], task: str) -> bool:
    """Check or test each program on each compiler, several at the same time."""

    def trouble(job: tuple[Path, str]) -> str | None:
        entry, compiler = job
        with tempfile.TemporaryDirectory(prefix="cinch-markdown.") as name:
            try:
                if task == "test":
                    tested(MAKE[compiler]("build", entry.resolve(), Path(name)))
                else:
                    MAKE[compiler]("check", entry.resolve(), Path(name))
            except BuildError as error:
                return str(error)
        return None

    ways = [*compilers(), "seed without options"] if task == "test" else compilers()
    jobs = [(entry, way) for entry in entries for way in ways]
    with ThreadPoolExecutor(6) as pool:
        troubles = list(pool.map(trouble, jobs))
    for (entry, compiler), found in zip(jobs, troubles, strict=True):
        shown = f"{entry} on {compiler}"
        print(f"ok {shown}" if found is None else f"FAILED {shown}\n{found}")
    return all(found is None for found in troubles)


def main(arguments: list[str]) -> int:
    match arguments:
        case ["check" | "test" as task, *files] if files:
            return 0 if check([Path(file) for file in files], task) else 1
        case ["build", compiler, file, output] if compiler in compilers():
            try:
                build(compiler, Path(file), Path(output))
            except BuildError as error:
                print(error, file=sys.stderr)
                return 1
            return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
