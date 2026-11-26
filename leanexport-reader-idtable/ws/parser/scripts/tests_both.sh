#!/bin/bash
# Run both LeanExport reader tests (from the final commit) against the baseline and the patched toolchain.
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
G="git -C $HOME/rhwork/lean4-cur"; C=${COMMIT:-HEAD}; W=$(mktemp -d)
$G show $C:tests/elab/leanExportParseIndexOrder.lean > $W/leanExportParseIndexOrder.lean
$G show $C:tests/elab/leanExportParse.lean > $W/leanExportParse.lean
echo "tests from commit $($G rev-parse --short $C); toolchains: snap-cur-base (master 451d44ed) and snap-cur-idt (451d44ed + patch)"
for v in base idt; do for t in leanExportParse leanExportParseIndexOrder; do
  out=$(~/rhwork/snap-cur-$v/bin/lean $W/$t.lean 2>&1); rc=$?
  printf '%-5s %-28s exit=%s errors=%s\n' $v $t.lean $rc $(printf '%s' "$out" | grep -c ': error:')
  [ -n "$out" ] && printf '%s\n' "$out" | sed "s|$W/||" | head -20
done; done
rm -rf $W
