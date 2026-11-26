#!/bin/bash
# Mutation check for the huge-index test: an IdTable that reduces every index mod 2^64.
# CONTROL = the patched Parse.lean unchanged; MUTANT = same with get?/contains/insert taking i % 2^64.
# Each is compiled as a scratch module and both test versions are run against it.
set -u
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
L=~/rhwork/snap-cur-idt/bin/lean; G="git -C $HOME/rhwork/lean4-cur"
W=$(mktemp -d); cd $W
$G show 5732bc0de1:src/LeanExport/Parse.lean > Control.lean
python3 -I - <<'PY'
s = open('Control.lean', encoding='utf-8').read()
reps = [
 ("def get? (t : IdTable α) (i : Nat) : Option α :=\n", "def get? (t : IdTable α) (i : Nat) : Option α :=\n  let i := i % 18446744073709551616\n"),
 ("def contains (t : IdTable α) (i : Nat) : Bool :=\n", "def contains (t : IdTable α) (i : Nat) : Bool :=\n  let i := i % 18446744073709551616\n"),
 ("def insert (t : IdTable α) (i : Nat) (x : α) : IdTable α :=\n", "def insert (t : IdTable α) (i : Nat) (x : α) : IdTable α :=\n  let i := i % 18446744073709551616\n"),
]
for a, b in reps:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open('Mutant.lean', 'w', encoding='utf-8').write(s)
PY
diff Control.lean Mutant.lean
for m in Control Mutant; do $L $m.lean -o $m.olean >/dev/null || { echo "BUILD FAILED $m"; exit 1; }; done
$G show c2f5ecbd64:tests/elab/leanExportParseIndexOrder.lean > old.lean
$G show 5732bc0de1:tests/elab/leanExportParseIndexOrder.lean > new.lean
for m in Control Mutant; do for t in old new; do
  sed "s/^import LeanExport.Parse$/import $m/" $t.lean > run_${m}_$t.lean
  out=$(LEAN_PATH=$W $L run_${m}_$t.lean 2>&1); rc=$?
  n=$(printf '%s\n' "$out" | grep -c ': error:')
  printf '%-8s test@%-11s exit=%s errors=%s  %s\n' $m $([ $t = old ] && echo c2f5ecbd64 || echo 5732bc0de1) $rc $n "$([ $rc = 0 ] && echo PASSES || echo FAILS)"
  [ $rc = 0 ] || printf '%s\n' "$out" | grep ': error:' | head -2 | sed "s|$W/||"
done; done
rm -rf $W
