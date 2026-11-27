#!/bin/bash
# One controlled run of `lake check --from-export` or `lake comparator`, sampled by timeline.py.
#
# usage: scripts/exp.sh LABEL TOOLCHAIN_DIR EXPORT.ndjson MEMORYMAX [check|comparator] [VAR=VALUE ...]
#   LABEL          name of the run (a summary line and a timeline file are written under it)
#   TOOLCHAIN_DIR  a Lean toolchain or stage1 build directory with bin/lake and bin/leanchecker
#   EXPORT.ndjson  the export to check (for `comparator`: the solution export)
#   MEMORYMAX      systemd MemoryMax for the whole run, e.g. 1800M; swap is disabled
#   VAR=VALUE      set for the Lake process only (Lake's sandbox clears the kernels' environment;
#                  timeline.py records whether any MIMALLOC_* variable reached a kernel)
# environment:
#   OUT        results directory (default ./results): OUT/summary.jsonl, OUT/tl/LABEL.jsonl
#   CHALLENGE  comparator mode: the challenge export (see scripts/mk_challenge.sh)
#   TOOLCHAIN_LD_LIBRARY_PATH  only if the toolchain needs extra shared libraries
# requirements: Linux with cgroup v2 and a systemd user session (systemd-run --user --scope with
#   memory delegation), bubblewrap (`bwrap`, used by Lake's sandbox), python3.
# Each run uses a fresh empty working directory; the comparator's config is scripts/comparator-config.json.
set -u
H=$(cd "$(dirname "$0")" && pwd)
[ $# -ge 4 ] || { sed -n '2,19p' "$0"; exit 64; }
L=$1 TC=$(cd "$2" && pwd) EXP=$(realpath "$3") MM=$4 MODE=${5:-check}; shift 4; [ $# -gt 0 ] && shift
OUT=${OUT:-$PWD/results}; mkdir -p "$OUT/tl"; OUT=$(cd "$OUT" && pwd)
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
case $MODE in
  check) cmd=(lake check --from-export "$EXP");;
  comparator)
    CH=$(realpath "${CHALLENGE:?set CHALLENGE=path/to/challenge.ndjson for comparator mode}")
    cp "$H/comparator-config.json" "$W/config.json"
    cmd=(lake comparator --config config.json --challenge-from-export "$CH" --solution-from-export "$EXP");;
  *) echo "mode must be check or comparator" >&2; exit 64;;
esac
cd "$W" && LD_LIBRARY_PATH=${TOOLCHAIN_LD_LIBRARY_PATH:-${LD_LIBRARY_PATH:-}} PATH=$TC/bin:/usr/bin:/bin \
  systemd-run --user --quiet --scope -p MemoryMax=$MM -p MemorySwapMax=0 -- \
  env "$@" python3 -I "$H/timeline.py" "$L" "$OUT/summary.jsonl" "$OUT/tl/$L.jsonl" "${cmd[@]}"
