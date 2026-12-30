#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# ///
"""Run the example of a blog on both compilers, with its posts and with some that have mistakes."""

import os
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from build import ROOT, SETTINGS, BuildError, build, compilers

BLOG = ROOT / "examples/blog/blog.cinch"
# The links in the index, which has the newest post first and leaves out the one that isn't
# published.
LINKS = [
    ("2026-07-18-pruning.html", "Pruning: when in doubt, wait"),
    ("2026-05-02-first-frost.html", "The first frost"),
]
# What some posts have, and what the program says about them
MISTAKES = {
    "2026-01-01-a.md": (
        "---\ntitle: a\ntags: b\n---\n",
        "1:1: Error in $.tags: parsing List failed, expected Array, but encountered String",
    ),
    "2026-01-02-b.md": (
        "---\r\ntitle: b\r\ntitle: c\r\n---\r\n",
        "3:1: duplicate mapping key title",
    ),
    "2026-01-03-c.md": (
        "---\ntags: []\n---\n",
        '1:1: Error in $: key "title" not found',
    ),
    "2026-01-04-d.md": (
        "# d\n",
        "1:1: a post starts with a line of ---, its data and another ---",
    ),
    "e.md": (
        "---\ntitle: e\n---\n",
        "1:1: the name of a post starts with its date, as in 2026-12-31-title.md",
    ),
}


def run(program: Path, posts: Path, pages: Path) -> tuple[int, str]:
    done = subprocess.run(
        [program, posts, pages],
        env=os.environ | SETTINGS,
        capture_output=True,
        text=True,
        check=False,
    )
    return done.returncode, done.stdout


def trouble(compiler: str, folder: Path) -> str | None:
    program, pages, wrong = folder / "blog", folder / "pages", folder / "wrong"
    pages.mkdir(parents=True)
    wrong.mkdir()
    try:
        build(compiler, BLOG, program)
    except BuildError as error:
        return str(error)

    for name, (text, _) in MISTAKES.items():
        (wrong / name).write_bytes(text.encode())
    messages = "".join(f"{name}:{said}\n" for name, (_, said) in MISTAKES.items())
    found = run(program, wrong, pages)
    if found != (1, messages) or list(pages.iterdir()):
        return f"posts with mistakes: {found}"

    found = run(program, BLOG.parent / "posts", pages)
    names = {page.name for page in pages.iterdir()}
    if found != (0, "") or names != {"index.html", *(name for name, _ in LINKS)}:
        return f"the posts: {found}, and these pages: {names}"
    links = re.findall(r'<a href="(.*?)">(.*?)</a>', (pages / "index.html").read_text())
    if links != LINKS:
        return f"the index: {links}"
    for name, title in LINKS:
        if f"<h1>{title}</h1>" not in (pages / name).read_text():
            return f"{name} has no title"
    return None


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="cinch-markdown.") as name:
        with ThreadPoolExecutor() as pool:
            jobs = {
                one: pool.submit(trouble, one, Path(name) / one) for one in compilers()
            }
        found = {compiler: job.result() for compiler, job in jobs.items()}
    for compiler, wrong in found.items():
        shown = f"the example of a blog on {compiler}"
        print(f"ok {shown}" if wrong is None else f"FAILED {shown}\n{wrong}")
    return 1 if any(found.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
