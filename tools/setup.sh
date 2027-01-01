#!/bin/sh
# Get everything the project needs under .work, without root: the Cinch compilers of the
# revision in tools/cinch-revision, and the test data.
set -eu
cd "$(dirname "$0")/.."

mkdir -p .work

# Cinch runs `clang`, and conda-forge's package only has `clang-21`. macOS has its own.
if [ "$(uname -s)" = Linux ]; then
    mkdir -p .work/bin
    ln -sfn "$(mise where conda:clang-21)/bin/clang-21" .work/bin/clang
fi

sh tools/test-data.sh

# A machine with several projects can keep the compilers of a revision in one place for all of
# them. Without that, build the seed here. Nothing may write to the shared folder.
revision=$(cat tools/cinch-revision)
shared=$HOME/.cache/cinch-toolchains/$(printf %.12s "$revision")
if [ -e "$shared/build/ready" ]; then
    # `ln` would put the link into a folder.
    [ -L .work/cinch ] || rm -rf .work/cinch
    ln -sfn "$shared" .work/cinch
    # Stage 3's links need lld, and this Clang uses it.
    lld=${shared%/*}/llvm/lto/clang
    [ ! -x "$lld" ] || ln -sfn "$lld" .work/bin/clang
    exit
fi
[ ! -L .work/cinch ] || rm .work/cinch
if [ ! -d .work/cinch/.git ]; then
    git init -q .work/cinch
fi
if [ "$(git -C .work/cinch rev-parse -q --verify HEAD || true)" != "$revision" ]; then
    git -C .work/cinch fetch -q --depth=1 https://github.com/iand675/cinch.git "$revision"
    git -C .work/cinch checkout -q --detach FETCH_HEAD
fi

seed=.work/cinch/seed
stamp=$seed/target/release/setup-stamp
runtime=$seed/runtime/target/release/libcinchruntime.a
wanted="$revision $(rustc --version)"
if [ "$(cat "$stamp" 2>/dev/null || true)" = "$wanted" ]; then
    # The compiler rebuilds its runtime when a source file is newer, and a restored cache is
    # older than a fresh checkout.
    if [ -f "$runtime" ]; then
        touch "$runtime"
    fi
else
    # The seed's own Cargo configuration allows one job. CARGO_BUILD_JOBS limits the build
    # on a shared machine.
    cargo build --release --locked -j "${CARGO_BUILD_JOBS:-$(getconf _NPROCESSORS_ONLN)}" \
        --manifest-path "$seed/Cargo.toml" --bin cinch
    printf '%s\n' "$wanted" >"$stamp"
fi
