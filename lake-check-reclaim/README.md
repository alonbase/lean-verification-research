# Lake: return the memory of the preliminary export parse before running kernels

| Path | Contents |
|---|---|
| `SUMMARY.md` | the change, the measurements and the limitations |
| `patch/0001-lake-check-release-free-memory.patch` | `git format-patch` of the change, against lean4 master `451d44ed52`; it also applies cleanly to `0e511b3aa1` (27 Nov 2026) |
| `test/release_free_memory.sh` | the regression test, also contained in the patch (`tests/misc/`) |
| `evidence/runs.jsonl` | one JSON record per measured run (`timeline.py` summary): cgroup `anon` peak, Lake's memory while the kernel runs, the checker's peak, wall time |
| `evidence/oom_kernel_log.txt` | kernel OOM records of the capped runs that failed |
| `evidence/regression_test.log`, `evidence/misc_test.log` | the test with the call (passes) and with the call removed (fails), 3 runs each |
| `evidence/provenance.log` | the final commit against the measured build: identical generated C for the changed Lean modules; the test passing under `ctest` |
| `evidence/nightly_runs.jsonl`, `evidence/nightly_oom_kernel_log.txt`, `evidence/nightly_repro.log` | the reproduction on the official `nightly-2026-11-26` toolchain (unpatched): the two runs that completed, the kernel OOM records of the two that were killed, and the run log |
| `evidence/oom_run_mapping.txt` | which kernel OOM record belongs to which run, and how that was established |
| `evidence/time_ab_runs.jsonl`, `evidence/time_ab.log` | the 3 alternating timing pairs (`tab-base-r*` unpatched, `tab-reclaim-r*` the measured candidate build) |
| `scripts/timeline.py` | the sampler used for every record (about every 100 ms: per-process `RssAnon`, the cgroup's `anon`, OOM events) |
| `scripts/exp.sh` | the run wrapper: one run in its own systemd scope with a memory limit and no swap |
| `scripts/mk_challenge.sh`, `scripts/comparator-config.json` | the small challenge export and the comparator configuration used for the `lake comparator` runs |

**Run labels in `runs.jsonl`:**

| label | build |
|---|---|
| `e1-base-*`, `e6-cap1800-upstream-*`, `e7-*-upstream` | unpatched master `451d44ed52` |
| `e1-idt-*`, `e6-cap1100-idt-*`, `e7-*-idt` | master + #16784 (IdTable) |
| `rf-*` | master + this change |
| `rfi-*` | master + #16784 + this change |
| `rfinal-*` | the final commit itself |
| `e2-*-pd0` / `e2-*-pdneg` | `MIMALLOC_PURGE_DELAY=0` / `-1` set for Lake only |
| `e3-*` | caps without, and with, the delay-0 workaround |
| `m-check-*`, `m-comparator-*` | the measurement matrix for the unpatched and IdTable builds |
| `n1126-*` | official `nightly-2026-11-26` (commit `e1228b8b45`), unpatched, its own export of `Lean` |
| `tab-base-r*` / `tab-reclaim-r*` | alternating pairs, unpatched master / master + this change (measured build `57fe785a8f`, generated C identical to the final commit's) |

**Conditions:**
- each run had its own systemd scope (`MemoryMax` as labelled, no swap) and the real `bwrap` sandbox;
- the host was Ubuntu 24.04 in a 6 GiB WSL2 VM, with GCC release builds and the bundled mimalloc v3.4.5;
- the host was not idle, so wall times are noisy.

## Reproducing a run

**Requirements.**
- Linux with cgroup v2 and a systemd user session that delegates memory (`systemd-run --user --scope -p MemoryMax=...` must work).
- `bwrap` (bubblewrap), for Lake's sandbox.
- `python3`.

**Toolchains.**
- *Unpatched:* a release build of lean4 master `451d44ed52`, or the official `nightly-2026-11-26` toolchain (commit `e1228b8b45`).
- *Patched:* the same master with the patch applied (`git am patch/0001-lake-check-release-free-memory.patch`), built as usual (`cmake --preset release`, then `make -C build/release`). The measured build's generated C for the two changed modules is identical to the final commit's (`evidence/provenance.log`).

**Exports.** Use the same toolchain's `leanexport`. For the nightly runs, use the nightly's own:
```
PATH=$TOOLCHAIN/bin:$PATH leanexport Lean > Lean.ndjson     # also Init, Std
TOOLCHAIN_DIR=$TOOLCHAIN scripts/mk_challenge.sh challenge-small.ndjson   # comparator runs only
```
sha256 of the master `451d44ed52` exports used here:
- `Lean.ndjson` `fe8bf1fdc415d19f359a56ea4862553a40c2253a4d7beec7f1408995cbfba29d`
- `Init.ndjson` `5062d17f4aca5e7b6e08f43a00208fa8d853a09c28d5a6f7880af957200f71c4`
- `Std.ndjson` `c79a213ea561d522a2b1c18c0750ad67b900ad39ac9c48d4c66c2ca0fa473443`
- `challenge-small.ndjson` `e7822f141168ca5721b91bf7ea6fcf2a7406b4591682850df23798b1c796ea6f`

The nightly's own `Lean` export: `f66541a87d1d659a88d8a6498012e203238b26aa7716fca0c5cc4e3cff4753b2`.

**Runs.** Results go to `$OUT` (default `./results`): one line in `summary.jsonl` per run, plus a timeline in `tl/LABEL.jsonl`.
```
scripts/exp.sh base-r1    $UNPATCHED Lean.ndjson 4400M check          # uncapped: memory profile
scripts/exp.sh base-cap   $UNPATCHED Lean.ndjson 1800M check          # fixed limit
scripts/exp.sh patched-r1 $PATCHED   Lean.ndjson 4400M check
CHALLENGE=challenge-small.ndjson scripts/exp.sh comp-r1 $UNPATCHED Lean.ndjson 4400M comparator
scripts/exp.sh pd0-r1 $UNPATCHED Lean.ndjson 4400M check MIMALLOC_PURGE_DELAY=0   # the workaround, Lake only
```
- A run killed by the memory limit writes no summary line; the kernel's OOM record (`journalctl -k`) shows it.
- The figures in `SUMMARY.md` are `cg_peak_anon_mb` (combined peak) and `lake_during_kernels_anon_mb.max` (Lake's highest sample while the kernel runs).
- **Test:** `tests/misc/release_free_memory.sh` runs under lean4's `ctest` (`ctest -R misc/release_free_memory` in `build/release/stage1`).
