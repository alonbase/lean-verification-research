#!/bin/bash
# Parser-level differential fuzz and mutation test of the LeanExport reader (from the independent review).
#  1. Regenerates the two 20,000-case corpora from fixed seeds (fuzz_gen.py) and prints their sha256.
#  2. Runs the old reader (master 451d44ed52, inlined) against
#     A. the reader compiled into the patched toolchain (snap-cur-idt), the configuration of the review;
#     B. the final commit's Parse.lean, inlined from git (run on the baseline toolchain);
#     S. as B, with expression 3 pre-bound in the old copy: a sanity check that must report mismatches.
#  3. Runs mutants M0-M8 of the final commit's reader against the final commit's test (fuzz_mutants.py).
# Each Lean process runs in its own systemd scope with MemoryMax=3000M.
set -euo pipefail
export LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
REPO=~/rhwork/lean4-cur; BASE=451d44ed52; FINAL=${FINAL:-8308b7ae2c}
S=$(dirname "$(realpath "$0")")
LB=~/rhwork/snap-cur-base/bin/lean; LI=~/rhwork/snap-cur-idt/bin/lean
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
cap() { systemd-run --user --scope -q -p MemoryMax=3000M -p MemorySwapMax=0 "$@"; }
echo "old reader: $(git -C $REPO rev-parse $BASE)"
echo "final:      $(git -C $REPO rev-parse $FINAL)"
echo "toolchains: snap-cur-base (master 451d44ed52), snap-cur-idt (451d44ed52 + the reader patch as measured)"
python3 -I "$S/fuzz_gen.py" "$W"
(cd "$W" && sha256sum cases.txt cases2.txt)
run() {  # label lean NEW [sanity]
  python3 -I "$S/fuzz_harness.py" "$REPO" "$BASE" "$3" "$W/h.lean" ${4:-}
  for c in cases.txt cases2.txt; do
    s=$(date +%s)
    out=$(cap "$2" --run "$W/h.lean" "$W/$c")
    printf '%-38s %-10s %s  (%ss)\n' "$1" "$c" "$(printf '%s\n' "$out" | tail -1)" $(( $(date +%s) - s ))
    if printf '%s\n' "$out" | grep -q '^MISMATCH'; then printf '%s\n' "$out" | head -12 | sed 's/^/    /'; fi
  done
}
echo "== differential (cases, ok = same constants, sameErr = same error string, mismatch)"
run "A old vs patched toolchain (review)" "$LI" toolchain
run "B old vs final source $FINAL" "$LB" "$(git -C $REPO rev-parse --short $FINAL)"
run "S sanity: old with expr 3 pre-bound" "$LB" "$(git -C $REPO rev-parse --short $FINAL)" sanity
echo "== mutants of the final reader, against the final test tests/elab/leanExportParseIndexOrder.lean"
mkdir "$W/m"; python3 -I "$S/fuzz_mutants.py" "$REPO" "$BASE" "$FINAL" "$W/m" > /dev/null
for f in "$W"/m/mut_*.lean; do
  n=$(basename "$f" .lean); rc=0; out=$(cap "$LB" "$f" 2>&1) || rc=$?
  e=$(printf '%s\n' "$out" | grep -c ': error' || true)
  first=$(printf '%s\n' "$out" | grep -m1 -A1 ': error' | tr '\n' ' ' | sed "s|$W/m/||g" | cut -c1-110 || true)
  printf '%-24s exit=%s errors=%-3s %-9s %s\n' "${n#mut_}" $rc "$e" "$([ $rc = 0 ] && echo SURVIVES || echo KILLED)" "$first"
done
