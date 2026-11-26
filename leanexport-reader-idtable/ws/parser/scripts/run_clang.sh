#!/bin/bash
# Clang data point: leanchecker built from the nightly-2026-11-24 sources (identical to master 451d44ed's
# LeanChecker.lean and LeanExport/Parse.lean) with the nightly's own lean/clang 23 (-O3), stock vs patched
# Parse.lean (renamed module CkLE.Parse; same code). Same scope limits and alternation as run_ladder.sh.
D=$WS/parser; R=$D/results/clang.jsonl; X=~/rhwork/prod/exports
N=~/rhwork/nightly-2026-11-24/lean-4.38.0-nightly-2026-11-24-linux; TM="python3 -I $D/scripts/treemem.py"
PWSH=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
hostcpu() { $PWSH -NoProfile -ExecutionPolicy Bypass -File "${WS_WIN}\checker\hostcpu.ps1" 2>/dev/null | tr -d '\r'; }
# sanity: stock build == shipped nightly leanchecker on a small export
for b in $N/bin/leanchecker ~/rhwork/clang-ab/base/.lake/build/bin/leanchecker ~/rhwork/clang-ab/idt/.lake/build/bin/leanchecker; do
  $b --from-export ~/rhwork/prod/small.ndjson 2>&1 | md5sum; done
one() { local v=$1 e=$2 r=$3 h=$(hostcpu)
  systemd-run --user --quiet --scope -p MemoryMax=5200M -p MemorySwapMax=0 -- \
    $TM "clang-$v|leanchecker|$e|$r|host=$h" $R ~/rhwork/clang-ab/$v/.lake/build/bin/leanchecker --from-export $X/$e.ndjson; }
for e in Init Lean; do for r in 1 2; do
  if [ $r = 1 ]; then one base $e $r; one idt $e $r; else one idt $e $r; one base $e $r; fi
done; done
echo CLANG-DONE
