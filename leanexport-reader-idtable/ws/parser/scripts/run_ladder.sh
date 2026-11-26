#!/bin/bash
# Production measurement ladder: baseline vs IdTable toolchains (current master 451d44ed, same tree,
# same compiler, same flags; only src/LeanExport/Parse.lean differs).
# usage: run_ladder.sh EXPORTS... (names under ~/rhwork/prod/exports, e.g. Init Std Lean)
# env: TOOLS="parseonly leanchecker lakecheck comparator" REPS=2
# Each run: own systemd scope, MemoryMax 5200M, no swap; tree-wide RssAnon sampled by treemem.py.
# Order alternates base/idt and flips every repetition. Host CPU before each run is recorded.
D=$WS/parser; R=${R:-$D/results/ladder.jsonl}; mkdir -p $D/results
X=~/rhwork/prod/exports; P=~/rhwork/prod; TM="python3 -I $D/scripts/treemem.py"
PWSH=/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe
hostcpu() { $PWSH -NoProfile -ExecutionPolicy Bypass -File "${WS_WIN}\checker\hostcpu.ps1" 2>/dev/null | tr -d '\r'; }
TOOLS=${TOOLS:-"parseonly leanchecker lakecheck comparator"}; REPS=${REPS:-2}
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
one() { # variant tool export rep
  local v=$1 t=$2 e=$3 r=$4 S=~/rhwork/snap-cur-$1 f=$X/$3.ndjson
  local h=$(hostcpu) cmd dir=$P
  case $t in
    parseonly)  cmd="$P/parseonly-$v $f";;
    leanchecker) cmd="$S/bin/leanchecker --from-export $f";;
    lakecheck)  dir=$P/proj-check;  cmd="$S/bin/lake check --from-export $f";;
    comparator) dir=$P/proj-comp;   cmd="$S/bin/lake comparator --config config.json --challenge-from-export $f --solution-from-export $f";;
  esac
  ( cd $dir && PATH=$S/bin:/usr/bin:/bin systemd-run --user --quiet --scope -p MemoryMax=5200M -p MemorySwapMax=0 -- \
      $TM "$v|$t|$e|$r|host=$h" $R $cmd )
}
for e in "$@"; do for t in $TOOLS; do for r in $(seq 1 $REPS); do
  if [ $((r % 2)) = 1 ]; then one base $t $e $r; one idt $t $e $r; else one idt $t $e $r; one base $t $e $r; fi
done; done; done
