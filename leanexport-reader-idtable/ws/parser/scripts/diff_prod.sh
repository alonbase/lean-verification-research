#!/bin/bash
# Differential test of the production change: the baseline and IdTable `leanchecker --from-export`
# (snap-cur-base vs snap-cur-idt, master 451d44ed) on every fixture, its renumbered variants
# (perm x3, gap, big ids, reversed), and the skeptic's random adversarial files.
# A case passes when exit code AND the complete stdout+stderr are byte-identical.
set -u
C=$WS/checker; D=$WS/parser
W=~/rhwork/prod/difffx; rm -rf $W; mkdir -p $W/fx $W/out
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
cp $C/fixtures/arena/*.ndjson $C/fixtures/adv/*.ndjson $W/fx/
for f in $C/fixtures/arena/*.ndjson; do b=$(basename $f .ndjson)
  for s in 1 2 3; do python3 -I $C/renumber.py perm $s $f $W/fx/$b.perm$s.ndjson >/dev/null; done
  for m in gap big rev; do python3 -I $C/renumber.py $m 0 $f $W/fx/$b.$m.ndjson >/dev/null; done
done
mkdir -p $W/rv $W/rv2
python3 -I $C/skeptic/rv_gen.py $W/rv 400 >/dev/null; python3 -I $C/skeptic/rv_gen2.py $W/rv2 300 >/dev/null
n=0; fail=0; declare -A V
for f in $W/fx/*.ndjson $W/rv/*.ndjson $W/rv2/*.ndjson; do
  n=$((n+1)); k=$(echo $f | sed "s|$W/||; s|/|_|g")
  for v in base idt; do
    timeout 60 ~/rhwork/snap-cur-$v/bin/leanchecker --from-export $f >$W/out/$k.$v 2>&1; echo "exit=$?" >>$W/out/$k.$v
  done
  if cmp -s $W/out/$k.base $W/out/$k.idt; then
    r=$(tail -1 $W/out/$k.base); V[$r]=$(( ${V[$r]:-0} + 1 ))
  else fail=$((fail+1)); echo "DIFF $k"; diff $W/out/$k.base $W/out/$k.idt | head -6; fi
done
echo "outcomes(base==idt): $(for r in "${!V[@]}"; do printf '%s:%s ' "$r" "${V[$r]}"; done)"
echo "distinct error first-lines:"; grep -h -m1 -iE 'error|exception|not found|twice' $W/out/*.base 2>/dev/null | sed -E 's/[0-9]+/N/g' | sort | uniq -c | sort -rn | head -25
echo "CASES=$n DIFFERENCES=$fail"
