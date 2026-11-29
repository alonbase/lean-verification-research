#!/bin/bash
# Stage S3 of the scheduled run (NOT run during preparation): memory-ceiling ladder for one configuration.
#   rl run --name rc-ladder-CFG --timeout 21600 --disk 6 --mem 4300M --wait 7200 \
#     -- env TOOLSET=t436 IN=.../input/compact/compact-solution.ndjson IDENT=.../input/compact/identity.json CFG=p2 CAPS="2048 1792 1536 1280 1024" TIMEOUT=2500 bash ladder.sh
# (caps <= the job's --mem; for a 4096 point use --mem 4300M)
# Runs CFG at each cap in CAPS, in the given (descending) order, and stops at the first cap that does not
# pass (OOM-killed, killed by timeout, or any verdict other than accept). Then, if BISECT=1 and the last
# passing and the first failing cap are more than STEP (default 100) MiB apart, one more run halfway.
# Result: the lowest passing MemoryMax for CFG, to STEP resolution; slowdown per cap from wall times.
# Every run is a full check (TIMEOUT default 2.5 x the uncapped wall, set explicitly).
set -u
. "$(dirname "$0")/common.sh"
IN=${IN:?set IN}
if [ -n "${IDENT:-}" ]; then eval "$(python3 -I -c "import json,sys; r=json.load(open(sys.argv[1])); print(f\"export EXPECT_SHA={r['sha256']} EXPECT_DECLS={r['counts']['decl']} EXPECT_EXPRS={r['counts']['ie']}\")" $IDENT)"; fi
EXPECT_SHA=${EXPECT_SHA:?set EXPECT_SHA or IDENT}; CFG=${CFG:?}; CAPS=${CAPS:?}; STEP=${STEP:-100}
export EXPECT_SHA EXPECT_DECLS EXPECT_EXPRS
O=${OUT:-$RC/ladder-$CFG-$(date +%Y%m%d-%H%M)}; mkdir -p $O; R=$O/results.jsonl
pass=""; fail=""
for cap in $CAPS; do
  TIMEOUT=${TIMEOUT:?set TIMEOUT} bash $S/run_one.sh lad-$CFG-$cap $CFG 1 $cap $IN $R ladder
  v=$(tail -1 $R | python3 -I -c "import json,sys; r=json.loads(sys.stdin.read()); print(r['verdict'] if r['input_identity_ok'] else 'input-identity-fail')")
  echo "cap $cap: $v"
  [ "$v" = input-identity-fail ] && { echo ABORT; exit 2; }
  if [ "$v" = accept ]; then pass=$cap; else fail=$cap; break; fi
  sleep 20
done
if [ "${BISECT:-1}" = 1 ] && [ -n "$pass" ] && [ -n "$fail" ] && [ $(( pass - fail )) -gt $STEP ]; then
  mid=$(( (pass + fail) / 2 / STEP * STEP ))
  TIMEOUT=$TIMEOUT bash $S/run_one.sh lad-$CFG-$mid $CFG 1 $mid $IN $R ladder
  v=$(tail -1 $R | python3 -I -c "import json,sys; print(json.loads(sys.stdin.read())['verdict'])")
  echo "cap $mid: $v"; [ "$v" = accept ] && pass=$mid || fail=$mid
fi
echo "LADDER $CFG lowest_pass=${pass:-none} highest_fail=${fail:-none} (MiB)"
python3 -I $S/summarize.py $R | tee $O/summary.txt
