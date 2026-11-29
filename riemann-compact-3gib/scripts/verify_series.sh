#!/bin/bash
# Check that the patch series in this package, applied to Lean v4.36.0, gives exactly the source tree
# of the prototype build, without touching any checkout: a throw-away index (GIT_INDEX_FILE), then
# `git read-tree v4.36.0`, `git apply --cached` of every patch in order, and `git write-tree`.
#   bash verify_series.sh LEAN4_CLONE [PATCH_DIR]
# LEAN4_CLONE: any clone of leanprover/lean4 that has the tag v4.36.0. Its working tree, index, HEAD and
# refs are not changed; `git apply --cached` and `write-tree` only add objects to its object store.
# Exit 0 iff the tree hash matches.
set -euo pipefail
repo=${1:?usage: verify_series.sh LEAN4_CLONE [PATCH_DIR]}
pd=$(cd "${2:-$(dirname "$0")/../patches}" && pwd)
WANT_BASE=611c117bfaf7b7ae1cfcf246ce6fba31e8f509e9   # v4.36.0
WANT_TREE=24cd152689ea64f2ba858a322ee9e9fa233adad1   # tree of the prototype's source commit 41009f630f
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
cd "$repo"
base=$(git rev-parse 'v4.36.0^{commit}')
echo "v4.36.0 = $base"
[ "$base" = "$WANT_BASE" ] || { echo "FAIL: v4.36.0 is not $WANT_BASE"; exit 1; }
export GIT_INDEX_FILE=$tmp/index
git read-tree v4.36.0
n=0
for p in "$pd"/[0-9][0-9][0-9][0-9]-*.patch; do
  git apply --cached "$p"
  n=$((n + 1)); echo "applied $(basename "$p")"
done
got=$(git write-tree)
echo "patches applied: $n"
echo "tree after the series: $got"
echo "expected tree:         $WANT_TREE"
if tip=$(git rev-parse -q --verify '41009f630f^{tree}' 2>/dev/null); then
  echo "41009f630f^{tree} in this clone: $tip"
  [ "$tip" = "$WANT_TREE" ] || { echo "FAIL: local 41009f630f has a different tree"; exit 1; }
fi
[ "$got" = "$WANT_TREE" ] && echo "TREE MATCH" || { echo "TREE MISMATCH"; exit 1; }
