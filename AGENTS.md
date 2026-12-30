# cinch-markdown

Markdown for Cinch, as the module `text/markdown`. Ben may offer it to Cinch's
standard library. Read [README.md](README.md) for what it does.

- Run project commands with `mise exec --` or `mise run`: `setup` once, then
  `lint` and `test` before each commit. Both compilers have to pass, and CI only
  has the seed. After a change to the Cinch code, also run `test` with
  `CINCH_RC_DEBUG=1`, which finds uses of freed memory.
- `tools/examples.py --show SUITE NUMBER` prints one example with what each
  compiler makes of it. After a change that makes more pass, run it with
  `--record`, and commit `tests/passing.txt` along with the change.
- The specs' text and examples are under CC BY-SA 4.0. Leave them in
  `.work/data`, and don't copy them into code, tests or documents.
- If code is translated from cmark or comrak, keep its notice.
- `src/` has the layout of `packages/stdlib/`, so that moving it there is a
  copy. Import nothing but the standard library. A new module also goes into
  `package.toml`.
- Design it from the specs and from what the rest of the library does. It's for
  any program, so no application decides what's in it, Ben's own included. What
  only one of them needs stays out.
- It's pure Cinch: no C, no effects, and no `#[diverges]`, so that tasks can
  call it. Input is untrusted unless the caller says otherwise.
- If the output changes, bring [docs/differences.md](docs/differences.md) in
  line. The code in README.md has to be in one of the `examples/`.
- Follow `.work/cinch/design/coding-style.md`, and look for functions in
  `.work/cinch/packages/stdlib` before writing one. `mise run fmt` formats, if
  `.work/cinch` has Stage 3.
- Nothing goes to Cinch's repository or forum before Ben has approved the text.
  Leave pushing to Ben.
