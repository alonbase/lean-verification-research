#!/bin/bash
# One measured checker run (inside an rl job).
#   run_one.sh LABEL CONFIG ROUND CAP_MB INPUT RESULTS.jsonl [STAGE]
# - sha256 of INPUT before and after the run, outside the capped scope (EXPECT_SHA: the canonical value;
#   SKIP_HASH=1 skips both hashes; only for fixtures whose identity is recorded elsewhere)
# - the run itself in a nested `systemd-run --user --scope` with MemoryMax=CAP_MB and MemorySwapMax=0
#   (rl: a nested scope sits outside the job's cgroup and must carry its own MemoryMax <= the job's);
#   measure.py starts the scope itself and samples it from outside (so the OOM killer cannot pick measure.py)
# - TIMEOUT (s, default 3600) kills the run (verdict 'killed')
# - run directory $WORK/riemann-compact/runs/<results dir name>/LABEL, copied to <results dir>/runs/LABEL
# - EXPECT_DECLS / EXPECT_EXPRS: counts the two-pass `streaming (...)` line must report
set -u
. "$(dirname "$0")/common.sh"
LABEL=$1; CFG=$2; ROUND=$3; CAP=$4; IN=$5; RES=$6; STAGE=${7:-run}
x=$(cfg_cmd "$CFG") || exit 64; PRE=${x%%|*}; CMD=${x#*|}; BIN=${CMD%% *}
[ -x "$BIN" ] || { echo "missing binary $BIN" >&2; exit 66; }
# run directory: per results directory (labels repeat across jobs), never reused; copied next to RESULTS after the run
RD=$W/runs/$(basename "$(dirname "$RES")")/$LABEL
[ -e "$RD" ] && { echo "run directory $RD exists (label reused in the same results directory)" >&2; exit 65; }
mkdir -p "$RD"
[ -w "$IN" ] && [ "${ALLOW_WRITABLE_INPUT:-0}" != 1 ] && echo "WARNING: input $IN is writable" >&2
sb=""; sa=""
[ "${SKIP_HASH:-0}" = 1 ] || sb=$(python3 -I $S/hash_input.py sha "$IN")
binsha=$(sha256sum "$BIN" | cut -c1-64)
lib=$(dirname "$(dirname "$BIN")")/lib/lean/libleanshared.so
libsha=$( [ -e "$lib" ] && sha256sum "$lib" | cut -c1-64 )
proto=$( [ -e "$(dirname "$(dirname "$BIN")")/PROTOTYPE_DO_NOT_PUBLISH" ] && echo true || echo false )
avail=$(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo)
# shellcheck disable=SC2086
python3 -I $S/measure.py run "$RD" --scope-unit "rc-$LABEL-$$" --cap "$CAP" -- \
  timeout --signal=KILL "${TIMEOUT:-3600}" env $PRE $CMD --from-export "$IN"
[ "${SKIP_HASH:-0}" = 1 ] || sa=$(python3 -I $S/hash_input.py sha "$IN")
python3 -I $S/measure.py finish "$RD" "$RES" label="$LABEL" stage="$STAGE" config="$CFG" toolset="$TOOLSET" round="$ROUND" \
  cap_mb="$CAP" input_path="$IN" input_bytes="$(stat -c %s "$IN")" input_sha256_before="$sb" input_sha256_after="$sa" \
  input_sha256_expected="${EXPECT_SHA:-}" binary="$BIN" binary_sha256="$binsha" libleanshared_sha256="$libsha" \
  prototype_env="$proto" flags="${CMD#"$BIN"}" env_prefix="$PRE" expect_decls="${EXPECT_DECLS:-}" expect_exprs="${EXPECT_EXPRS:-}" \
  mem_available_mib_before="$avail" rl_unit="${RL_HELD:-}" rundir="$RD"
mkdir -p "$(dirname "$RES")/runs" && cp -r "$RD" "$(dirname "$RES")/runs/"   # timelines kept on D: with the results
