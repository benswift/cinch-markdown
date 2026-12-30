# cinch-markdown

Markdown for the standard library of [Cinch](https://cinch.systems/), as the
module `text/markdown`. It's written in Cinch. It's meant to parse CommonMark
and GitHub's extensions into a tree with source positions, and to render HTML
from the tree.

There's no parser yet, only the tests for one. `markdown/to-html` returns the
whole text as one paragraph.

It hasn't been proposed to Cinch yet. Until it's in the library, a program can
name it in its `package.toml`, and imports `text/markdown` either way:

```toml
[dependencies]
"benswift/markdown" = { path = "../cinch-markdown" }
```

## Development

[mise](https://mise.jdx.dev/) gets the tools:

```sh
mise run setup
mise run test
```

`setup` also fetches the CommonMark and GitHub specs and cmark's tests, which
aren't part of this repository. `test` builds a small program with both of
Cinch's compilers and compares its HTML with that of each example, byte for
byte. Nine examples in GitHub's spec, which is based on CommonMark 0.29,
contradict CommonMark 0.31.2. They don't count.

The program runs with the settings of Cinch's own library tests: a stack of 8
MB, which is what a task has, and a check that all memory is freed.

## Licence

[Apache 2.0](LICENSE)
