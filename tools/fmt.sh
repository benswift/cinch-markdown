#!/bin/sh
# Format the Cinch code, or with --check say what isn't formatted. Only Stage 3 has a formatter,
# and setup doesn't build that, so where it's missing this does nothing.
set -eu
cd "$(dirname "$0")/.."

cinch=.work/cinch/build/bootstrap/stage3/cinch
if [ -x "$cinch" ]; then
    "$cinch" fmt "$@" src tests examples
else
    echo "Stage 3 isn't in .work/cinch, so this leaves out the layout of the code."
fi
