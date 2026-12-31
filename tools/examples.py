#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# ///
"""Run the specs' examples and cmark's pathological input, and count what passes.

    tools/examples.py [--record] [--show SUITE NUMBER]

It builds tests/render.cinch with both compilers and compares their output with the expected
HTML, byte for byte. tests/passing.txt lists what has to pass. --record adds what passes now to
that list, and --show prints one example with what each compiler makes of it.

Each example is also repeated in a long document. That has no expected HTML, but it has to
finish, and both compilers have to give the same.
"""

import argparse
import json
import os
import re
import resource
import subprocess
import sys
import tempfile
import time
import types
import warnings
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

from build import ROOT, SETTINGS, BuildError, build, compilers

DATA = ROOT / ".work/data"
PASSING = ROOT / "tests/passing.txt"
FENCE = "`" * 32
GITHUB = ["table", "strikethrough", "autolink", "tagfilter", "tasklist", "footnotes"]
# What cmark-gfm's tests have for HTML that doesn't matter
ANYTHING = "<IGNORE>\n"
# The limit for one pathological document
SECONDS = 5
# cmark's documents that nest deeper than text/markdown does. They only have to finish.
DEEPER = {
    "nested strong emph",
    "issue #389",
    "nested block quotes",
    "empty lines in deeply nested lists",
    "empty lines in deeply nested lists in blockquote",
}
# How long the documents are that repeat an example. A loop that uses stack for each step runs out
# of it at this size.
LONG = 200_000
# How many programs run at once. More would make the times of pathological input unreliable.
WORKERS = min(6, os.cpu_count() or 1)


@dataclass(frozen=True)
class Example:
    number: int
    section: str
    line: int
    markdown: str
    html: str
    extensions: list[str]


@dataclass
class Suite:
    name: str
    examples: list[Example]
    # Those that CommonMark 0.31.2 gives another result for
    superseded: set[int] = field(default_factory=set)


def examples(name: str, extensions: list[str]) -> Suite:
    """The examples of a file in the format of the specs, where a tab is written as an arrow."""
    found: list[Example] = []
    section, part = "", None
    texts: dict[str, list[str]] = {}
    needs: list[str] = []
    start = 0
    lines = (DATA / f"{name}.txt").read_text(encoding="utf-8").split("\n")
    for number, line in enumerate(lines, 1):
        if part is None:
            if line.startswith(f"{FENCE} example"):
                needs = line.removeprefix(f"{FENCE} example").split()
                texts, part, start = {"markdown": [], "html": []}, "markdown", number
            elif heading := re.match(r"#+ (.*)", line):
                section = heading[1]
        elif line == FENCE:
            markdown, html = (
                "".join(f"{one}\n" for one in texts[key]).replace("→", "\t")
                for key in ("markdown", "html")
            )
            if "disabled" in needs:
                # cmark-gfm skips the two examples of task lists in its spec, because it writes
                # a checkbox as its own tests have it, with the attributes in another order.
                needs = ["tasklist"]
                html = re.sub(
                    r'<input( checked="")? disabled="" type="checkbox">',
                    r'<input type="checkbox"\1 disabled="" />',
                    html,
                )
            found.append(
                Example(
                    len(found) + 1,
                    section,
                    start,
                    markdown,
                    html,
                    [*extensions, *needs],
                )
            )
            part = None
        elif line == "." and part == "markdown":
            part = "html"
        else:
            texts[part].append(line)
    return Suite(name, found)


def suites() -> list[Suite]:
    commonmark = examples("commonmark", [])
    gfm = examples("gfm", [])
    newest = {one.markdown: one.html for one in commonmark.examples}
    gfm.superseded = {
        one.number
        for one in gfm.examples
        if not one.extensions and newest.get(one.markdown, one.html) != one.html
    }
    return [
        commonmark,
        gfm,
        examples("gfm-extensions", GITHUB),
        examples("cmark-regression", []),
    ]


def pathological(name: str) -> dict[str, tuple[str, re.Pattern[str]]]:
    """The documents of cmark's own script, each with what its HTML has to match."""
    script = types.ModuleType(name)
    cmark = types.ModuleType("cmark")
    cmark.CMark = lambda **_: None  # type: ignore[attr-defined]
    sys.modules["cmark"] = cmark
    arguments, sys.argv = sys.argv, [name]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", SyntaxWarning)
        # tools/test-data.sh checks that the file is the one we've read.
        exec((DATA / f"{name}.py").read_text(), script.__dict__)  # noqa: S102
    sys.argv = arguments
    return script.pathological


def render(program: Path, documents: list[Example], seconds: float) -> list[str] | str:
    """The HTML of each document, or what went wrong."""
    with tempfile.NamedTemporaryFile("w", suffix=".json") as file:
        given = [
            {"markdown": one.markdown, "extensions": one.extensions}
            for one in documents
        ]
        json.dump(given, file, ensure_ascii=False)
        file.flush()
        try:
            done = subprocess.run(
                [program, file.name],
                capture_output=True,
                check=False,
                timeout=seconds,
                env=os.environ | SETTINGS,
            )
        except subprocess.TimeoutExpired:
            return f"took more than {seconds} s"
    if done.returncode != 0:
        return f"status {done.returncode} {done.stderr.decode(errors='replace')[:200]}".strip()
    return json.loads(done.stdout)


def results(program: Path, suite: Suite) -> dict[int, str]:
    """What a program makes of each example. If one ends it, the others run alone."""
    together = render(program, suite.examples, 60)
    if not isinstance(together, str):
        return {
            one.number: html for one, html in zip(suite.examples, together, strict=True)
        }
    alone = {one.number: render(program, [one], SECONDS) for one in suite.examples}
    return {
        number: html if isinstance(html, str) else html[0]
        for number, html in alone.items()
    }


def passes(example: Example, html: str) -> bool:
    return html == example.html or (example.html == ANYTHING and html.startswith("<"))


def long_documents(everything: list[Suite]) -> dict[str, str]:
    """Each example again and again, and one document with many labels, by what they repeat."""
    found = {
        one.markdown: f"{suite.name} {one.number}"
        for suite in everything
        for one in suite.examples
        if one.markdown.strip()
    }
    documents = {
        name: text * (LONG // len(text.encode()) + 1) for text, name in found.items()
    }
    # They go down and then up. Without its balance, a map of them would be two long lists.
    labels = [f"{n:05}" for n in (*range(20_000, 0, -1), *range(20_001, 40_001))]
    uses = "".join(f"[^{n}] " for n in labels)
    documents["footnotes"] = uses + "".join(f"\n\n[^{n}]: note" for n in labels)
    return documents


def finished(programs: dict[str, Path], everything: list[Suite]) -> bool:
    """Render the long documents, and say which ones don't finish or differ."""
    documents = long_documents(everything)

    def attempt(job: tuple[str, str]) -> str | int:
        compiler, name = job
        long = Example(1, name, 0, documents[name], "", GITHUB)
        html = render(programs[compiler], [long], SECONDS)
        return html if isinstance(html, str) else hash(html[0])

    jobs = [(compiler, name) for compiler in programs for name in documents]
    with ThreadPoolExecutor(WORKERS) as pool:
        outcomes = dict(zip(jobs, pool.map(attempt, jobs), strict=True))
    for compiler in programs:
        passed = sum(isinstance(outcomes[compiler, name], int) for name in documents)
        print(f"{compiler:7}{'repeated':20}{passed:4} of {len(documents)}")
    wrong = {
        name: said
        for name in documents
        if len(said := {outcomes[compiler, name] for compiler in programs}) > 1
        or any(isinstance(one, str) for one in said)
    }
    for name, said in wrong.items():
        errors = [one for one in said if isinstance(one, str)]
        print(f"FAILED, {name} repeated:", *(errors or ["the compilers differ"]))
    return not wrong


def listed() -> dict[str, set[str]]:
    lines = PASSING.read_text().splitlines() if PASSING.exists() else []
    pairs = (line.split(": ", 1) for line in lines if ": " in line)
    return {name: set(values.split(", ")) for name, values in pairs}


def record(passing: dict[str, set[str]]) -> None:
    def order(value: str) -> tuple[int, str]:
        return (int(value), "") if value.isdigit() else (0, value)

    lines = [
        f"{name}: {', '.join(sorted(values, key=order))}\n"
        for name, values in passing.items()
        if values
    ]
    PASSING.write_text("".join(lines))


def show(suite: Suite, number: int, programs: dict[str, Path]) -> None:
    one = suite.examples[number - 1]
    print(f"{suite.name} {number}, line {one.line}, {one.section} {one.extensions}")
    print(f"--- Markdown\n{one.markdown}--- expected\n{one.html}", end="")
    for compiler, program in programs.items():
        found = render(program, [one], SECONDS)
        print(
            f"--- {compiler}\n{found if isinstance(found, str) else found[0]}", end=""
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    parser.add_argument("--record", action="store_true")
    parser.add_argument("--show", nargs=2, metavar=("SUITE", "NUMBER"))
    options = parser.parse_args()
    # A program that crashes leaves no core file
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

    programs = {name: ROOT / f".work/render-{name}" for name in compilers()}
    with ThreadPoolExecutor() as pool:
        builds = {
            name: pool.submit(build, name, ROOT / "tests/render.cinch", program)
            for name, program in programs.items()
        }
    for name, made in builds.items():
        if isinstance(error := made.exception(), BuildError):
            print(f"tests/render.cinch doesn't build on {name}\n{error}")
            return 1
        made.result()

    everything = suites()
    if options.show:
        name, number = options.show
        show(next(s for s in everything if s.name == name), int(number), programs)
        return 0

    # What passes on every compiler, by suite
    passing: dict[str, set[str]] = {}
    differences: list[str] = []
    for suite in everything:
        found = {c: results(program, suite) for c, program in programs.items()}
        counted = [e for e in suite.examples if e.number not in suite.superseded]
        for compiler, htmls in found.items():
            passed = {str(e.number) for e in counted if passes(e, htmls[e.number])}
            left = f", {len(suite.superseded)} superseded" if suite.superseded else ""
            print(f"{compiler:7}{suite.name:20}{len(passed):4} of {len(counted)}{left}")
            passing[suite.name] = passing.get(suite.name, passed) & passed
        differences += [
            f"{suite.name} {e.number}"
            for e in suite.examples
            if len({htmls[e.number] for htmls in found.values()}) > 1
        ]

    cases = {
        name: pathological(name) for name in ("cmark-pathological", "gfm-pathological")
    }
    runs = [(c, n, title) for c in programs for n in cases for title in cases[n]]

    def attempt(run: tuple[str, str, str]) -> tuple[bool, float]:
        compiler, name, title = run
        markdown, expected = cases[name][title]
        extensions = ["table"] if name.startswith("gfm") else []
        start = time.monotonic()
        html = render(
            programs[compiler],
            [Example(1, name, 0, markdown, "", extensions)],
            SECONDS,
        )
        taken = time.monotonic() - start
        fine = not isinstance(html, str) and (
            title in DEEPER or bool(expected.search(html[0]))
        )
        return fine, taken

    with ThreadPoolExecutor(WORKERS) as pool:
        outcomes = dict(zip(runs, pool.map(attempt, runs), strict=True))
    for name in cases:
        for compiler in programs:
            mine = {
                t: o for (c, n, t), o in outcomes.items() if (c, n) == (compiler, name)
            }
            passed = {title for title, (fine, _) in mine.items() if fine}
            slowest = max(mine, key=lambda title: mine[title][1])
            print(
                f"{compiler:7}{name:20}{len(passed):4} of {len(mine)}, "
                f"the slowest {mine[slowest][1]:.2f} s ({slowest})"
            )
            passing[name] = passing.get(name, passed) & passed

    fine = finished(programs, everything) and not differences
    if differences:
        print("The compilers differ on:", ", ".join(differences))
    if options.record:
        record(passing)
        return 0 if fine else 1
    before = listed()
    lost = [
        f"{name} {one}"
        for name, wanted in before.items()
        for one in sorted(wanted - passing.get(name, set()))
    ]
    new = sum(len(now - before.get(name, set())) for name, now in passing.items())
    if new:
        print(f"{new} more pass than tests/passing.txt lists. Run with --record.")
    if lost:
        print("FAILED, and tests/passing.txt lists them:", ", ".join(lost))
    return 0 if fine and not lost else 1


if __name__ == "__main__":
    sys.exit(main())
