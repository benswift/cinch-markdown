#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# ///
"""Name the Cinch code in README.md that isn't in an example, because both compilers check those."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    text = (ROOT / "README.md").read_text()
    blocks = re.findall(r"^```cinch\n(.*?)^```", text, re.DOTALL | re.MULTILINE)
    examples = [file.read_text() for file in (ROOT / "examples").rglob("*.cinch")]
    strange = [
        block for block in blocks if not any(block in example for example in examples)
    ]
    for block in strange:
        print(f"README.md: this isn't in an example:\n{block}")
    return 1 if strange or not blocks else 0


if __name__ == "__main__":
    sys.exit(main())
