# LeanExport reader: arrays for dense indices (memory)

A change to `src/LeanExport/Parse.lean` in lean4. It cuts the reader's memory, and with it the memory of `leanchecker --from-export`, `lake check --from-export` and `lake comparator`. This directory holds the patch, a summary, and everything needed to check and reproduce the measurements. Start with `SUMMARY.md`.

The code is also at https://github.com/alonbase/lean4/commit/8308b7ae2c30144fba4955ede2da447dc301412f (branch `leanexport-reader-idtable` of `alonbase/lean4`).

| Path | Contents |
|---|---|
| `patch/0001-leanexport-parser-idtable.patch` | the change, as `git format-patch` of commit `8308b7ae2c` against lean4 master `451d44ed52`. It also applies cleanly to master `6c625aaacc` (26 Nov 2026). |
| `patch/leanexport-parser-idtable.gitbundle` | the final commit and the earlier reviewed commits, with their original hashes. It needs only `451d44ed52`. |
| `SUMMARY.md` | the change, its results and its cost, in one page |
| `OBJECTIONS.md` | anticipated objections and answers |
| `PROVENANCE.md` | the commit chain, what changed after review, which source the measured binaries came from, the build-artifact comparison, and the upstream check |
| `evidence/MEASUREMENTS.md` | all results, with **definitions of the metrics and units** |
| `evidence/raw/` | `ladder.jsonl` (80 runs), `ladder-cg.jsonl` (12 runs with cgroup sampling) and `clang.jsonl` (8 runs): one JSON record per run |
| `evidence/logs/` | the differential test (also rerun from inside this bundle), upstream test runs, tests on both toolchains, mutation check, the parser-level fuzz and mutation test with its provenance, build-artifact comparison, provenance, upstream check, environment (kernel, compilers, flags), export checksums, and the Clang build and runs |
| `ws/` | the scripts and fixtures, laid out as the scripts expect: `ws/parser/scripts`, `ws/checker`, `ws/harness`; `ws/review` holds the independent reviewer's original fuzz scripts, verbatim |
| `SCRUB.txt` | the path substitutions applied to this bundle and their verification |
| `SHA256SUMS` | checksums of every file in the bundle |

**Metric names used everywhere** (details in `evidence/MEASUREMENTS.md`):
- **sampled peak anonymous memory**: from the cgroup's `anon` counter, or from the sum of `RssAnon` over the process tree, sampled about every 50 ms;
- **exact high-water mark of total RSS**: `ru_maxrss`.

All memory figures are MiB.

## Reproducing (Linux x86-64; about 6 GiB RAM is enough; run one job at a time)
```sh
export WS=$PWD/ws WS_WIN=$(wslpath -w "$WS" 2>/dev/null)   # WS_WIN is only used for the host-CPU probe under WSL
```
1. **Toolchains.**
   - Get a lean4 worktree at `~/rhwork/lean4-cur` on `451d44ed52`, with gmp and libuv in `~/rhwork/prefix` (see `ws/harness/build_tree.sh`).
   - Then run `PATCH=$PWD/patch/0001-leanexport-parser-idtable.patch bash ws/parser/scripts/mk_snapshots.sh`. This makes `~/rhwork/snap-cur-{base,idt}` and the parse-only probes.
2. **Exports.** Run `bash ws/parser/scripts/mk_exports.sh` and compare the checksums with `evidence/logs/exports.sha256`.
   - The renumbered and synthetic inputs are produced by `run_hostile.sh`.
   - `small.ndjson` (a 1 MiB export used only for a sanity check) is not included. Any small export works.
3. **Memory.**
   - `bash ws/parser/scripts/run_ladder.sh Init Std Lean`.
   - `bash ws/parser/scripts/run_hostile.sh`.
   - `R=$WS/parser/results/ladder-cg.jsonl TOOLS="leanchecker lakecheck comparator" bash ws/parser/scripts/run_ladder.sh Lean`.
   - Each run gets its own `systemd-run --user --scope` with `MemoryMax=5200M` and `MemorySwapMax=0`.
4. **Behaviour.**
   - `bash ws/parser/scripts/diff_prod.sh`;
   - `bash ws/parser/scripts/tests_both.sh`;
   - `bash ws/parser/scripts/mutant_trunc64.sh`;
   - `bash ws/parser/scripts/fuzz_diff.sh`: the 40,000-case parser-level fuzz and the mutants M0–M8, a few minutes in total;
   - in the build directory, `ctest -R "lake/tests/check-|lake/tests/comparator-|pkg/leanchecker|elab/leanExportParse"`, with `jq` on `PATH`.
5. **Clang.** `PATCHED_PARSE=<patched Parse.lean> bash ws/parser/scripts/mk_clang_ab.sh`, then `bash ws/parser/scripts/run_clang.sh`. This needs the `nightly-2026-11-24` toolchain.
6. **Provenance and upstream.** First run `git fetch patch/leanexport-parser-idtable.gitbundle 'refs/*:refs/*'` in the lean4 worktree. Then run `provenance_check.sh`, `artifact_compare.sh`, `environment.sh`, and `upstream_check.sh` with `PART=git`, then with `PART=gh`.

## Conditions
- **Machine.** WSL2 (Ubuntu 24.04) with a 6 GiB VM, on a Windows host that ran unrelated work at 26–63 % CPU.
- **Build.** GCC 13.3 `release`, with mimalloc, for all runs except the Clang pair.
- **Repetitions.** Two runs per configuration, in alternating order.
- **Comparator.** Measured with one export as both challenge and solution.
- **Not measured.** Exports larger than `Lean` (824 MB), for example Mathlib.
