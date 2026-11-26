#!/bin/bash
# The commands that produced the two measured toolchain snapshots and the parse-only probes, collected
# into one script (they were run interactively). Requires a lean4 worktree at ~/rhwork/lean4-cur on
# master 451d44ed52 and the user prefix (gmp, libuv) that build_tree.sh expects.
set -euo pipefail
WS=${WS:?set WS to the ws directory of the bundle}
T=~/rhwork/lean4-cur; B=$T/build/release/stage1
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
# 1. baseline build and snapshot
git -C $T checkout -q 451d44ed52
TREE=lean4-cur bash $WS/harness/build_tree.sh 6
S=~/rhwork/snap-cur-base; mkdir -p $S && cp -a $B/bin $B/include $B/lib $S/ && git -C $T rev-parse HEAD > $S/SOURCE_COMMIT
# 2. patched build and snapshot (the measured build used c2f5ecbd64's Parse.lean; the final commit's
#    Parse.lean generates identical C, see PROVENANCE.md)
(cd $T && git apply --include=src/LeanExport/Parse.lean ${PATCH:?set PATCH to the patch file})   # only Parse.lean, as in the measured build
TREE=lean4-cur bash $WS/harness/build_tree.sh 6
S=~/rhwork/snap-cur-idt; mkdir -p $S && cp -a $B/bin $B/include $B/lib $S/ && (cd $T && git rev-parse HEAD > $S/SOURCE_COMMIT && git diff HEAD > $S/SOURCE_DIFF.patch)
# 3. parse-only probes, one per toolchain
P=~/rhwork/prod; mkdir -p $P/po; cp $WS/parser/scripts/ParseOnly.lean $P/po/; cd $P/po
for v in base idt; do S=~/rhwork/snap-cur-$v; $S/bin/lean -c ParseOnly-$v.c ParseOnly.lean && $S/bin/leanc -O3 ParseOnly-$v.c -o $P/parseonly-$v; done
# 4. working directories for the Lake runs
mkdir -p $P/proj-check $P/proj-comp; cp $WS/parser/scripts/proj-comp/config.json $P/proj-comp/
