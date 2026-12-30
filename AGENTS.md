# cinch-markdown

A Markdown library for Cinch, written in Cinch, that may become one of Cinch's
own packages. Read [README.md](README.md) for what it does so far.

- Run project commands with `mise exec --` or `mise run`: `setup` once, then
  `lint` and `test` before each commit. Both compilers have to pass.
- `tools/examples.py --show SUITE NUMBER` prints one example with what each
  compiler makes of it. After a change that makes more pass, run it with
  `--record`, and commit `tests/passing.txt` along with the change.
- The specs' text and examples are under CC BY-SA 4.0. Leave them in
  `.work/data`, and don't copy them into code, tests or documents.
- If code is translated from cmark or comrak, keep its notice.
- The library is pure Cinch: no C, no effects, and no `#[diverges]`, so that
  tasks can call it. Input is untrusted unless the caller says otherwise.
- Follow `.work/cinch/design/coding-style.md`, and look for functions in
  `.work/cinch/packages/stdlib` before writing one. `mise run fmt` formats.
- Leave out what only one application needs.
- Nothing goes to Cinch's repository or forum, or anywhere public, before Ben
  says so. Leave pushing to Ben.
