#!/bin/sh
# Fetch the specs and cmark's tests into .work/data. They stay out of the repository, because
# the specs' text is under CC BY-SA 4.0. Each file is from a fixed revision and has a checksum.
set -eu
cd "$(dirname "$0")/.."
mkdir -p .work/data

# macOS may only have the second one.
if command -v sha256sum >/dev/null; then sum=sha256sum; else sum="shasum -a 256"; fi

get() {
    file=.work/data/$1
    if [ ! -f "$file" ] || ! printf '%s  %s\n' "$2" "$file" | $sum -c --status; then
        curl -sSf "https://raw.githubusercontent.com/$3" -o "$file"
        printf '%s  %s\n' "$2" "$file" | $sum -c
    fi
}

# CommonMark 0.31.2
get commonmark.txt 257c41ad946f7a1414a499aca402a1aa8fdac3678532266611348c1cf54f4b80 \
    commonmark/commonmark-spec/9103e341a973013013bb1a80e13567007c5cef6f/spec.txt
# GitHub's spec and the tests of its extensions, from cmark-gfm 0.29.0.gfm.14
gfm=github/cmark-gfm/7fe8904ee31fa24b772ae565c4908b1394850de6/test
get gfm.txt 7d8e5814befec287ac116786d81ff14e0adc9b13295b4494649e995408fd871c $gfm/spec.txt
get gfm-extensions.txt a2a45e98be9fca95f564f927265a0f63beea6cae5369d1cf4bde44caa51b2a3a $gfm/extensions.txt
get gfm-pathological.py b200aa0fd6c3199cc0fdaff59c759f862f8f18b5824dc4b33afd8892376aaf69 $gfm/pathological_tests.py
# cmark 0.31.2
cmark=commonmark/cmark/eec0eeba6d31189fd828314576494566d539b1e3/test
get cmark-regression.txt aaa16d0e50464dfd03628acb4eaa4db462efb3ae523d7419ba15787add74d3ed $cmark/regression.txt
get cmark-pathological.py 6cb0471a67bada46eb9efa42baf09546e5015f1e9aec499e9513e641fa59d930 $cmark/pathological_tests.py
