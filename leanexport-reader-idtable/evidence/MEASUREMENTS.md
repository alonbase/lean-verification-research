# Measurements: LeanExport reader, `HashMap` tables vs `IdTable`

All raw records are in `raw/`, and all logs in `logs/`. The scripts that produced them are in `../ws/parser/scripts/`. Every figure below can be recomputed from the raw records, e.g. with `../ws/parser/scripts/summarize_ladder.py`.

## Units and metrics

**All memory figures are MiB (2^20 bytes).** The record fields are named `*_mb`, but they hold MiB. File sizes are given in bytes; "MB" next to an export name means 10^6 bytes.

| Field in the records | What it is | Exact or sampled | Includes |
|---|---|---|---|
| `cg_peak_anon_mb` (in `ladder-cg.jsonl` only) | peak of the `anon` counter in the run's own cgroup (`memory.stat`) | **sampled**: about every 50 ms plus the `/proc` scan time | anonymous memory of every process in the run, each page charged once. Includes the sampler, about 5 MiB (`cg_start_anon_mb`). |
| `tree_peak_anon_mb` | peak over samples of the **sum of `RssAnon`** (`/proc/PID/status`) over the command and all its descendants | **sampled** (same interval) | anonymous resident pages only. Excludes file-backed pages such as mapped binaries and page cache. A page shared copy-on-write after `fork` would be counted once per process. |
| `peak_anon_mb_by_exe` | the same, per executable name: the largest single-process `RssAnon` seen | **sampled** | one process at a time |
| `max_child_maxrss_mb` | `getrusage(RUSAGE_CHILDREN).ru_maxrss`, the figure `/usr/bin/time -v` reports | **exact high-water mark** of **total RSS** (anonymous plus file-backed) | the largest single descendant that was waited for, not a sum. For `lake check` and `lake comparator` it demonstrably does not include the sandboxed checker (its CPU time is missing from `user_s`), so there it is Lake's own peak only. |

**Limits of the sampled metrics.**
- A sampled peak is a lower bound on the true peak: a spike shorter than the sampling interval can be missed.
- The cgroup's exact `memory.peak` file does not exist on the kernel used (5.15.153.1-microsoft-standard-WSL2; the file was added in Linux 5.19), so there is no exact anonymous high-water mark. See `logs/environment.log`, which also records the OS, CPU, compilers and effective build flags.

**Double counting.**
- In the Lean rerun (`ladder-cg.jsonl`), `cg_peak_anon_mb` and `tree_peak_anon_mb` agree to within 6 MiB in all 12 runs. So the summed tree figures in that rerun are not inflated by fork-time double counting.
- The earlier runs (`ladder.jsonl`) record only the tree sum.

## Configuration
- **Source.** lean4 master `451d44ed52`, built twice in one worktree:
  - baseline: unmodified;
  - patched: the patch's `src/LeanExport/Parse.lean`. It was measured at commit `c2f5ecbd64`, whose generated C is identical to the final commit's; see `../PROVENANCE.md`.
- **Build.**
  - GCC 13.3.0, the `release` CMake preset, bundled mimalloc, stage1.
  - Each build was copied to a snapshot: `bin`, `include` and `lib`.
  - `logs/artifact_compare.log` lists every file that differs between the two snapshots.
- **Clang.** A second pair of `leanchecker` binaries was built with the toolchain `nightly-2026-11-24` and its own `lean` and clang 23.1.3 at `-O3`, from sources identical to master `451d44ed`: stock `Parse.lean` and the patched one. Build log: `logs/clang_build.log`.
- **Machine.**
  - x86-64 Linux (Ubuntu 24.04) under WSL2, with a 6 GiB VM.
  - Each run had its own systemd scope: `MemoryMax=5200M`, `MemorySwapMax=0`.
  - Runs alternated baseline/patched, with the order flipped on the second repetition, and there were 2 repetitions per cell.
  - The host ran unrelated work at 26–63 % CPU; each record's label carries the value (`host=N`). That affects time, which is not reported as a result here, and the overlap that tree sums depend on. Per-process memory does not depend on it.
- **Workloads.** Exports written by the baseline `leanexport`. Checksums: `logs/exports.sha256`.

  | Name | Content | Bytes | Lines |
  |---|---|---|---|
  | `Init` | `leanexport Init` | 369,175,586 | 6.9 M |
  | `Std` | `leanexport Std` | 607,557,442 | 10.9 M |
  | `Lean` | `leanexport Lean` | 823,583,439 | 14.4 M |
  | `Init-gap` | `Init` with every index i renumbered to 3i+7 | see checksums | |
  | `Init-rev` | `Init` with every kind numbered in reverse | see checksums | |
  | `big-rev` | 10 M one-node expressions bound in reverse order | see checksums | |
  | `big-hold` | one expression at index 2^40, then 10 M in order | see checksums | |

- **Tools.**
  - `parseonly`: `ParseOnly.lean`, which calls the toolchain's `LeanExport.parseStream` on the file and exits.
  - `leanchecker --from-export F`.
  - `lake check --from-export F`, in an empty directory.
  - `lake comparator --config config.json --challenge-from-export F --solution-from-export F`. It uses the **same export as challenge and solution**, with theorem `Nat.add_comm` and the three standard axioms.
- **What Lake holds.** Lake parses the export, and the comparator parses challenge then solution, before it spawns the sandboxed checker. The parse results are dead by then (`src/lake/Lake/CLI/Check.lean:987–988` and `verifyMatch`). The memory Lake's process still shows while the checker runs is memory its allocator has not returned.

## Lean export, cgroup peak (`raw/ladder-cg.jsonl`, sampled peak anonymous memory, MiB)

| Tool | Baseline (run 1 / run 2) | Patched | Change |
|---|---|---|---|
| `leanchecker` | 1364 / 1364 | 784 / 784 | −42.5 % |
| `lake check` | 2347 / 2353 | 1335 / 1348 | −42.9 % (mean of runs) |
| `lake comparator` | 2169 / 2702 | 1353 / 1354 | −37.6 % (lowest vs lowest) to −49.9 % (highest vs highest) |

- **Comparator spread.** The baseline comparator varies between runs, and the cgroup counter shows the variation is real memory. It depends on how much freed memory Lake's process still holds when the checker peaks. Lake's own sampled peak is stable: 1911 MiB baseline and 1230 MiB patched.
- **Exact maxrss.** For the same `leanchecker` runs, `max_child_maxrss_mb` (exact total-RSS high-water mark) is 1458 / 1457 → 878 / 875 MiB (−40 %).

## Size ladder (`raw/ladder.jsonl`, first 48 records; sampled peak `RssAnon`, max of 2 runs, MiB)

"Process" is `peak_anon_mb_by_exe`, and "tree sum" is `tree_peak_anon_mb`.

| Export | Tool | Measure | Baseline | Patched | Change |
|---|---|---|---:|---:|---:|
| Init | parse only | process | 651 | 310 | −52 % |
| Init | leanchecker | process | 660 | 367 | −44 % |
| Init | lake check | Lake process | 656 | 315 | −52 % |
| Init | lake check | tree sum | 1116 | 633 | −43 % |
| Init | comparator | Lake process | 909 | 556 | −39 % |
| Init | comparator | tree sum | 1373 | 868 | −37 % |
| Std | parse only | process | 881 | 499 | −43 % |
| Std | leanchecker | process | 886 | 606 | −32 % |
| Std | lake check | Lake process | 888 | 505 | −43 % |
| Std | lake check | tree sum | 1633 | 1024 | −37 % |
| Std | comparator | Lake process | 1289 | 904 | −30 % |
| Std | comparator | tree sum | 1885 | 1020 | −46 % |
| Lean | parse only | process | 1366 | 678 | −50 % |
| Lean | leanchecker | process | 1367 | 784 | −43 % |
| Lean | lake check | Lake process | 1367 | 678 | −50 % |
| Lean | lake check | tree sum | 2350 | 1350 | −43 % |
| Lean | comparator | Lake process | 1919 | 1230 | −36 % |
| Lean | comparator | tree sum | 2695 | 1611 | −40 % |

- **Variation.** The comparator tree sums vary between repetitions: Init patched 629 / 868, Lean patched 1611 / 1348, Lean baseline 2416 / 2695. Per-process peaks vary by at most 2.6 %.
- **Exact maxrss.** `max_child_maxrss_mb` for `leanchecker`, max of 2 runs: Init 758 → 471 (−37.9 %), Std 985 → 703 (−28.6 %), Lean 1465 → 883 MiB (−39.7 %).
- **Where the peak falls.** In the baseline `leanchecker`, the sampled peak equals the parse-only peak to within 1 MiB on Lean and 5 MiB on Std. The patched `leanchecker` peaks above its parse-only figure (784 vs 678 MiB on Lean), presumably during replay; that is not observed directly. So the end-to-end reduction (−43 %) is smaller than the parse-only one (−50 %).

## Layouts that `leanexport` does not write (`raw/ladder.jsonl`, last 32 records; `logs/hostile.log`; sampled peak `RssAnon`, MiB)

`Init-gap`, `Init-rev` and `big-rev` have no dense prefix. `big-hold` has one out-of-range index followed by a dense run.

| Input | Baseline peak (MiB) | Patched peak (MiB) |
|---|---|---|
| `Init-gap` (parse only) | 658 / 652 | 652 / 653 |
| `Init-rev` (parse only) | 650 / 667 | 665 / 650 |
| `big-rev` (parse only) | 678 / 678 | 678 / 678 |
| `big-hold` (parse only) | 678 / 678 | 354 / 356 |

`leanchecker` on the same inputs:

| Input | Baseline peak (MiB) | Patched peak (MiB) |
|---|---|---|
| `Init-gap` | 658 / 666 | 664 / 653 |
| `Init-rev` | 651 / 659 | 651 / 655 |
| `big-rev` | 680 / 680 | 680 / 679 |
| `big-hold` | 680 / 681 | 349 / 351 |

- **What was measured.** On `Init-gap`, `Init-rev` and `big-rev`, memory was unchanged within the run-to-run spread, about ±2 %. `big-hold` keeps the full saving, because its single outlier goes to the map and the dense run still goes to the array.
- **By construction.** An index that does not extend the dense prefix goes to the same `HashMap` as before. Such an input therefore uses the previous map, plus an `Array` that holds only the entries of whatever dense prefix exists, plus one small wrapper object per table.
- **What is not claimed.** No bound is claimed for every possible input. Array capacity slack and map resizing interact differently on every layout. Only the layouts above were measured.
- **Where the saving is lost.** Once the array's size reaches an index already stored in the map, the array stops growing. A file with an early swapped pair (indices 1, 0, 2, 3, …) therefore gets essentially no saving.

**Measured time cost on these layouts (disclosed as a cost, not presented as a precise figure).** The tables give the mean of 2 runs per build, with the range over the 4 baseline/patched pairings in brackets.

Parse only:

| Input | User CPU | Wall |
|---|---|---|
| `Init-gap` | **+4.3 %** [+2.8, +5.7] | +5.9 % [+2.8, +9.1] |
| `Init-rev` | **+4.7 %** [+2.3, +7.1] | +0.6 % [−5.4, +7.2] |
| `big-rev` | **+9.1 %** [+7.4, +10.9] | +7.1 % [+3.0, +11.4] |
| `big-hold` | +1.6 % [0.0, +3.2] | −3.6 % [−7.5, +0.6] |

`leanchecker` end to end:

| Input | User CPU | Wall |
|---|---|---|
| `Init-gap` | −3.4 % [−9.2, +3.1] (within noise) | −3.6 % [−9.6, +3.1] |
| `Init-rev` | +0.8 % [−0.6, +2.2] | +0.4 % [−0.9, +1.7] |
| `big-rev` | **+6.8 %** [+3.1, +10.5] | +7.3 % [+3.7, +11.0] |
| `big-hold` | +1.0 % [−1.0, +3.1] | −0.3 % [−2.0, +1.3] |

So in these runs, parsing the three layouts without a dense prefix (`Init-gap`, `Init-rev`, `big-rev`) took **about 4–9 % more CPU time**, with single pairings ranging from +2 % to +11 %. Other layouts were not measured. On real-size inputs (`Init-gap`, `Init-rev`), the end-to-end `leanchecker` cost was within run-to-run noise. On the synthetic 10 M one-node file, it was about +7 %. The presumed cause is the extra frontier comparison and the wrapper object on every lookup and insert; it was not profiled.

**Limitations of these time figures:**
- 2 runs per build;
- a non-idle host (25–47 % CPU from unrelated work, recorded per run);
- WSL2, and GCC only (the Clang pair was not run on these layouts);
- no instruction counts and no idle-machine runs.

A repeat of the same baseline binary on `Init-gap` differed by 13 % in `leanchecker` user time, which bounds what these numbers can show. For contrast, parse-only user CPU on the dense exports was −6.1 % (`Init`), −1.7 % (`Std`) and −2.8 % (`Lean`) under the same conditions. That is not claimed as a speed-up.

## Clang (`raw/clang.jsonl`; sampled peak `RssAnon` of `leanchecker` (`tree_peak_anon_mb`), MiB)

| Export | Stock (run 1 / run 2) | Patched | Change |
|---|---|---|---|
| Init | 662 / 661 | 368 / 366 | −44 % |
| Lean | 1359 / 1357 | 779 / 779 | −43 % |

- `max_child_maxrss_mb` for Lean is 1414 / 1416 → 839 / 838 MiB.
- **Sanity check.** On a 1 MiB export (`small.ndjson`), the toolchain's shipped `leanchecker`, the stock build and the patched build give identical output (`logs/clang.log`).
- Only `leanchecker` was built with Clang.

## Behaviour
- **Differential test** (`logs/diff_prod.log`, `ws/parser/scripts/diff_prod.sh`).
  - **Inputs.** 889 exports, each run through the baseline and the patched `leanchecker`:
    - 45 fixtures: 24 from `leanprover/lean-kernel-arena@cb0665b7` (Apache-2.0) and 21 hand-written adversarial ones;
    - 144 renumbered variants of the arena fixtures (perm ×3, gap, +2^40, reversed);
    - 700 random exports with out-of-order, duplicate, dangling and >2^64 indices.
  - **Result.** Exit code and complete stdout+stderr are byte-identical in all 889.
  - **Outcomes.** 102 accepted, 562 parse errors and 225 kernel rejections.
- **Tests on both toolchains** (`logs/tests_both.log`). `tests/elab/leanExportParse.lean` and the new `tests/elab/leanExportParseIndexOrder.lean`, both taken from the final commit, pass on the baseline and on the patched toolchain. The new test's expected outputs therefore hold for the unpatched reader too.
- **Upstream tests on the patched toolchain** (`logs/ctest_patched.log`). These pass, 13 of 13:
  - `lake/tests/check-*` and `lake/tests/comparator-*`;
  - `pkg/leanchecker`;
  - `elab/leanExportParse` and `elab/leanExportParseIndexOrder`.

  `check-json` and `comparator-json` first skipped for lack of `jq`. Their rerun with `jq` is appended to the log, followed by a rerun of the two reader tests at the final commit.
- **Mutation check** (`logs/mutant_trunc64.log`). An `IdTable` that reduces every index mod 2^64 passes the test as it was at `c2f5ecbd64`. The final test fails it with `Name index 18446744073709551617 bound twice`. The unmutated control passes both versions.

## Parser-level differential fuzz and mutation test (`logs/fuzz.log`, `ws/parser/scripts/fuzz_diff.sh`)
These come from an independent review of the patch: a separate Claude agent that had not seen the earlier reviews, run on 26 Nov 2026. It wrote the generators, the harness and the mutants. The bundled scripts regenerate its files byte for byte (`logs/fuzz_provenance.log`), and its three original scripts are in `ws/review/`. The runs in `logs/fuzz.log` are a rerun with the bundled scripts, which also covers the final commit.

**What is compared.** One Lean process holds both readers:
- the old one, master `451d44ed52`'s `Parse.lean`, inlined and renamed;
- the new one.

For every case, both parse the same in-memory input. The harness compares either the full error string, or `constOrder` followed by the kind, name, `levelParams`, type and value of every constant, as printed. This is **parser-level** equivalence, which is different from the 889-export test above:
- that test runs the whole `leanchecker`, including the kernel;
- this one stops at `parseStream`'s result.

**Corpora.** Two of 20,000 cases each, generated from fixed seeds by `fuzz_gen.py`. The sha256 of each corpus is in the log.

| Corpus | Seed | Content |
|---|---|---|
| `cases.txt` | 12345 | 1–14 random lines per case (names, levels, expressions, axioms, theorems), sometimes after a dense prefix, often shuffled. Indices 0..8, plus 2^32, 2^63, 2^64−1 and 2^64+1 in about 5 % of positions. |
| `cases2.txt` | 777 | Well-formed DAGs whose names, levels and expressions are numbered densely, permuted, with gaps (including 2^64+1 and 2^70), or with one swapped pair (catch-up). About 20 % of cases have one duplicated or dropped line. |

**Results** (counts: same constants / same error / mismatch):

| Run | New reader | `cases.txt` | `cases2.txt` |
|---|---|---|---|
| A | compiled into the patched toolchain, which was built from `c2f5ecbd64`'s `Parse.lean` (the review's configuration) | 242 / 19,758 / **0** | 10,614 / 9,386 / **0** |
| B | the final commit `8308b7ae2c`'s `Parse.lean`, inlined from git | 242 / 19,758 / **0** | 10,614 / 9,386 / **0** |
| S (sanity) | as B, but the old copy pre-binds expression 3, a deliberate difference | 186 / 17,995 / 1,819 | 4,758 / 5,168 / 10,074 |

- **Matches the review.** Run A reproduces the review's recorded counts exactly, and run S reproduces its 10,074.
- **Detection.** The sanity run shows that the harness detects a difference in the reader's state.

**Mutation test.** Each mutant is the final commit's `Parse.lean` with one change, inlined in front of the final commit's `tests/elab/leanExportParseIndexOrder.lean`. A mutant is killed if Lean reports an error.

| Mutant | Change | Result |
|---|---|---|
| M0 patched / M0 unpatched | none: the final reader / the master reader | both pass (controls) |
| M1 | pure `Array`: the sparse map is ignored | killed |
| M2 | `contains` ignores the sparse map | killed |
| M3 | `get?` ignores the sparse map | killed |
| M4 | any index ≥ size is appended to the array | killed |
| M5 | `contains` checks the sparse map only for indices > size | killed |
| M6 | `get?` reads the sparse map only for indices > size | killed |
| M7 | index 0 of names is pre-bound in the sparse map instead of the array | survives: behaviour is the same, and only memory and speed change |
| M8 | every index reduced mod 2^64 | killed (`Name index 18446744073709551617 bound twice`) |

In the review, M8 survived the test as it was at `c2f5ecbd64`. The test was then strengthened (`PROVENANCE.md`, and `logs/mutant_trunc64.log` for both versions of the test).

**Limitations.**
- The cases are small: at most a few dozen lines, with small index ranges plus a few huge values.
- Many cases end in an error: 98.8 % of `cases.txt` and 46.9 % of `cases2.txt`. `cases.txt` therefore mainly exercises error paths and error order. `cases2.txt` contributes the 10,614 cases that parse successfully.
- Outputs are compared through their printed form, so two results that print the same would not be told apart.
- No real exports are used, and the kernel does not run. The checker-level evidence is the 889-export test above.
- Like all testing, this shows no difference on these inputs. It is not a proof of equivalence; the invariant argument is in `OBJECTIONS.md` #2.
