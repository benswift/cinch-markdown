# cinch-markdown

A Markdown parser and HTML renderer for [Cinch](https://cinch.systems/), written
in Cinch. It reads CommonMark 0.31.2, GitHub's extensions (tables,
strikethrough, task lists, bare addresses and footnotes) and front matter. A
program gets a tree with the place of each node in the text, and can change the
HTML of any node.

The module is `text/markdown`. It only imports the standard library, and could
become part of it.

## Setup

Clone this repository beside your project, and name it in the project's
`package.toml`:

```toml
[dependencies]
"benswift/markdown" = { path = "../cinch-markdown" }
```

Build with the revision of Cinch in
[tools/cinch-revision](tools/cinch-revision), and with the compiler in its
`seed` folder. Stage 3, the compiler that's written in Cinch, passes the same
tests, but can't use a package from a folder yet.

## Usage

```cinch
import data/string as string
import text/markdown as markdown

export main

main: [IO] Int
main = do
  ioWrite (string/to-bytes (markdown/to-html markdown/github "Hello, *world*\n"))
  0
```

`github` turns on GitHub's extensions, and `common-mark` has none. The
[options](src/text/markdown/options.cinch) can also be set one by one, as in
`Options { ..github, footnotes = False }`.

`to-html` is for documents that anyone can have written. HTML in them shows as
text, and links only work for `http`, `https`, `mailto` and relative addresses.
For an author you trust, `render (usual Trusted) (parse options text)` keeps
both as they are.

`parse` gives the [tree](src/text/markdown/tree.cinch). Places in it are offsets
in bytes, and `lines` and `point` find the line and the column.
[docs/differences.md](docs/differences.md) lists where the result isn't the same
as in cmark, on GitHub or in mdast.

## Front matter

With the option `front-matter`, a document can start with data in YAML between
two lines of `---`, or in TOML between two of `+++`. The first node of the tree
is then a `FrontMatter` with that text. To read YAML into a record, use Cinch's
`text/yaml`, and derive `FromJSON` for the record:

```cinch
divided text = case markdown/parse options text of
  markdown/FrontMatter _ markdown/Yaml value : body -> do
    found <-? about value
    Ok (found, body)
  _ -> Err "1:1: a post starts with a line of ---, its data and another ---"
```

```cinch
about value = case yaml/parse value of
  Ok json -> result/map-err (string/concat "1:1: ") (parse-either parse-json (to-value json))
  Err error -> Err (message error)
```

[examples/blog/blog.cinch](examples/blog/blog.cinch) is the whole program. It
reads a folder of posts like Jekyll's, and writes a page for each and an index.

`text/yaml` reads only part of YAML. A string over several lines is an error
unless it follows a `|` or a `>`, and so is a list that isn't indented further
than its key.

## Syntax of your own

The parser takes no new syntax. A program can give a meaning of its own to
Markdown that's already there, and then others can still read the document. For
a block, use a code block with a name after its fence, which can also have
Markdown in it. In a paragraph, use a link such as
`[map](symbol:data/list/map)`. A [`Renderer`](src/text/markdown/html.cinch) says
how each node shows:

```cinch
show-block block = case block of
  markdown/Code _ "mermaid" _ -> markdown/Tagged "pre" [("class", "mermaid")]
  markdown/Code _ "note" text -> markdown/Instead (note text)
```

[examples/article.cinch](examples/article.cinch) is the whole program. The tree
is plain data, so a program can also change it before it renders.

## Limits

- Quotes and lists nest up to 1,000 levels, and so do inlines. Deeper markers
  show as text.
- Links take up to 100,000 bytes from definitions, or the size of the document
  if that's more. Links after that show as text.
- Up to 500,000 cells are added to the short rows of a document's tables.
- The tree takes about ten times as much memory as the text, and up to 200 times
  if that's full of markers. Nothing else limits the size, so set a limit for
  documents from strangers.

## Moving it into Cinch's library

`src/` has the layout of `packages/stdlib`. The licence is the same as Cinch's,
and none of the code comes from another Markdown library.

- Most tests use the examples of the CommonMark and GitHub specs (CC BY-SA 4.0)
  and cmark's tests (BSD). `setup` downloads them, so they aren't in this
  repository. Cinch could do the same, or keep them with their licences, as in
  `tooling/conformance/corpora`.
- The tests run from Python, and those of Cinch's library from Rust.
- [fold.cinch](src/text/markdown/fold.cinch) has Unicode's full case folding,
  and [map.cinch](src/text/markdown/map.cinch) is a balanced map. In
  `data/unicode` and `data/map`, other modules could use them too.

## Development

[mise](https://mise.jdx.dev/) gets the tools. In a fresh clone, run
`mise trust`, `mise run setup`, `mise run lint` and `mise run test`.

`setup` builds the seed in `.work`, and downloads the specs and cmark's tests.
`test` compares the HTML of every example, and runs cmark's hostile documents
and long ones that repeat each example.
[tests/library.cinch](tests/library.cinch) has the tests for places, untrusted
documents, HTML from the caller and limits, which also run in a build without
options. The programs have 8 MB of stack, as a task does, and have to free all
of their memory. If `.work/cinch` has Stage 3 as well, the tests run on both
compilers.

## Licence

[Apache License 2.0 with LLVM exceptions](LICENSE), like Cinch itself. The table
in [fold.cinch](src/text/markdown/fold.cinch) is derived from the
[Unicode Character Database](https://www.unicode.org/ucd/), © Unicode, Inc.,
under the [Unicode License v3](https://www.unicode.org/license.txt).
