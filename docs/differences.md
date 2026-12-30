# Where the output differs from other programs

The library passes every example of CommonMark 0.31.2, and those of GitHub's
spec that don't contradict it. For some documents that the specs have no example
of, other programs give another result. Comparing the output for random
documents has shown these cases.

## cmark

cmark 0.31.2 is the reference program for CommonMark. In all of these cases,
markdown-it and micromark agree with this library.

- `[a]: /b` with `---` on the next line is a definition and a thematic break.
  cmark shows the dashes as text.
- After a line of a block quote that ends with a backslash, the next line can
  leave out its `>`. Spaces at the start of that line aren't part of the text,
  but cmark keeps them.
- `\&copy;` after the fence of a code block is the text `&copy;`, as in a
  paragraph. cmark makes it `\©`.
- `<!C>` in a paragraph is HTML, even after a `<!--` that has no end. cmark
  shows it as text.
- `<![CDATA[ a ]]]>` and `<!----->` in a paragraph are HTML. cmark shows them as
  text.
- In the `alt` of an image, a line ending stays as it is. cmark writes a space.

## GitHub

GitHub's spec doesn't cover footnotes, and leaves cases of the other extensions
open. There, this library follows
[cmark-gfm](https://github.com/github/cmark-gfm), GitHub's version of cmark. It
differs in these cases:

- `~~a ~b~~` is struck out, as in micromark.
- `[see http://example.com]` has a link in it, because the brackets aren't one.
- `_see http://example.com_ now` has a link in the emphasis, as in micromark.
- `www..example`, `a@.example` and `http://example_` are text, because the spec
  has rules for a domain that they break.
- `&x1;` at the end of an address isn't part of it. The spec says so for letters
  and digits between `&` and `;`, and cmark-gfm only looks for letters.
- `- [x]` is a task if its text starts on the next line, as in micromark. With
  nothing but a space after the box, it isn't one, as on github.com.
- Definitions can come right before the header of a table, as in micromark.
- When a line of dashes has more or fewer cells than the line above it, both are
  text. The paragraph can still have a table further down, as in micromark.
- Footnotes are numbered in the order in which the main text refers to them, and
  then come those that only other footnotes refer to. If only unused footnotes
  refer to one, it doesn't show.

## mdast

The nodes are named as in [mdast](https://github.com/syntax-tree/mdast), but the
two kinds of list are nodes of their own, and so is HTML in a paragraph. A link
or an image that uses a definition already has its address and title. The values
of code blocks and HTML blocks keep their last line ending.

The places are the same as in micromark's trees, with these exceptions:

- A block ends before the white space at the end of its last line.
- A code block without a closing fence ends with its last line.
- A code block that starts in the middle of a tab has the place of the tab.
- The place of a table cell is that of its text, without the space around it and
  the pipes.
- Cells to the right of a table's last column aren't in the tree.
