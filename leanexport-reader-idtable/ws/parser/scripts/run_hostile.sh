#!/bin/bash
# Hostile index layouts at full scale (the cases where a promoting dense/sparse design regressed):
#   Init-gap  every index i -> 3i+7 (nothing is dense; all entries go to the sparse map)
#   Init-rev  every kind numbered in reverse (nothing extends the dense prefix until the very end)
#   big-rev   10M expressions bound in reverse, minimal payload (per-entry overhead dominates)
#   big-hold  one expression at 2^40 bound first, then 10M in order (dense must not be blocked)
set -eu
C=$WS/checker; D=$WS/parser; X=~/rhwork/prod/exports
[ -s $X/Init-gap.ndjson ] || python3 -I $C/renumber.py gap 0 $X/Init.ndjson $X/Init-gap.ndjson
[ -s $X/Init-rev.ndjson ] || python3 -I $C/renumber.py rev 0 $X/Init.ndjson $X/Init-rev.ndjson
[ -s $X/big-rev.ndjson ]  || python3 -I $C/skeptic/rv_big.py 10000000 rev  $X/big-rev.ndjson
[ -s $X/big-hold.ndjson ] || python3 -I $C/skeptic/rv_big.py 10000000 hold $X/big-hold.ndjson
ls -l $X; md5sum $X/Init-gap.ndjson $X/Init-rev.ndjson $X/big-rev.ndjson $X/big-hold.ndjson
TOOLS="parseonly leanchecker" REPS=2 $D/scripts/run_ladder.sh Init-gap Init-rev big-rev big-hold
echo HOSTILE-DONE
