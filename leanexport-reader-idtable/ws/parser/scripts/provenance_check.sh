#!/bin/bash
# Provenance of the commits and of the measured binaries.
set -u
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
cd ~/rhwork/lean4-cur; B=451d44ed52; A=c2f5ecbd64; R=5732bc0de1; F=${FINAL:-submit/leanexport-parser-idtable}
for c in $A $R $F; do git log -1 --format="%h  tree %T  author %an <%ae>  parent %p  subject: %s" $c; done
echo "=== measured patched snapshot was built from $A's Parse.lean?"
git diff $B $A -- src/LeanExport/Parse.lean | cmp - ~/rhwork/snap-cur-idt/SOURCE_DIFF.patch && echo "yes: snap-cur-idt/SOURCE_DIFF.patch == git diff $B $A -- src/LeanExport/Parse.lean"
echo "=== files changed $A -> $R"; git diff --stat $A $R
echo "=== $R -> final: tree identical? $([ $(git rev-parse $R^{tree}) = $(git rev-parse $F^{tree}) ] && echo yes || echo NO) (author, committer, date and message differ)"
echo "=== generated C of LeanExport.Parse at $A vs $R (stage1 lean of the patched build)"
W=$(mktemp -d); L=build/release/stage1/bin/lean; LP=build/release/stage1/lib/lean
for c in $A $R; do mkdir -p $W/$c/LeanExport; git show $c:src/LeanExport/Parse.lean > $W/$c/LeanExport/Parse.lean
  LEAN_PATH=$LP $L --root=$W/$c $W/$c/LeanExport/Parse.lean -c $W/$c.c >/dev/null || echo "compile failed $c"; done
cmp $W/$A.c $W/$R.c && echo "identical C ($(wc -c < $W/$A.c) bytes, sha256 $(sha256sum < $W/$A.c | cut -c1-16))"
rm -rf $W
echo "=== full diff $A -> $R"; git diff $A $R
echo "=== commit message $A"; git log -1 --format=%B $A
echo "=== commit message $R"; git log -1 --format=%B $R
echo "=== commit message final ($(git rev-parse --short $F))"; git log -1 --format=%B $F
