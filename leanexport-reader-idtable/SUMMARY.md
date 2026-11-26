# Summary: arrays for dense indices in the LeanExport reader

**Code.** Commit [`8308b7ae2c`](https://github.com/alonbase/lean4/commit/8308b7ae2c30144fba4955ede2da447dc301412f) on lean4 master `451d44ed52`. It is branch `leanexport-reader-idtable` of `alonbase/lean4`, and the same change is in [`patch/0001-leanexport-parser-idtable.patch`](patch/0001-leanexport-parser-idtable.patch). It is +38/−6 lines in `src/LeanExport/Parse.lean`, plus a test.

## Problem
- `LeanExport.Parse` keeps every name, level and expression of an export in a `Std.HashMap Nat _`, although `leanexport` numbers each kind densely from 0.
- This reader's peak sets the peak of `leanchecker --from-export`.
- `lake check --from-export` and `lake comparator` parse the export inside Lake before spawning the checker. In these measurements, Lake's process still held roughly 70–80 % of its parse-time peak while the checker ran.

## Change
- A small `IdTable` keeps the dense prefix of each kind in an `Array`. Any other index goes to a `Std.HashMap`, as before.
- It is designed to accept every index order, gap and size that the current reader accepts, with the same results and errors. This was checked on the 889 exports and the 40,000 parser cases below, not proven.
- `parseStream` and `ExportedEnv` are unchanged.
- con-leche and con-agua use the same structure.

## Memory
- **Workload.** The `Lean` export, 823,583,439 bytes.
- **Builds.** lean4 master `451d44ed52`, GCC release, unpatched and patched.
- **Metric.** Sampled peak of the run's cgroup `anon` counter, in MiB, two runs each. Definitions of this and the other metrics are in [`evidence/MEASUREMENTS.md`](evidence/MEASUREMENTS.md).

| | unpatched | patched |
|---|---|---|
| `leanchecker --from-export` | 1364 / 1364 | 784 / 784 |
| `lake check --from-export` | 2347 / 2353 | 1335 / 1348 |
| `lake comparator` (same export as challenge and solution) | 2169 / 2702 | 1353 / 1354 |

- **Exact high-water mark.** `ru_maxrss` (total RSS) of `leanchecker` is 1458 / 1457 → 878 / 875 MiB.
- **Smaller exports.** `Init` and `Std` show −30 to −52 % per process.
- **Clang.** A Clang 23 build of `leanchecker` gives 1359 → 779 MiB.
- **Larger exports.** Exports larger than `Lean`, such as Mathlib, were not measured.

## Layouts without a dense prefix (cost)
- **Layouts measured.** Three, none of which `leanexport` writes:
  - `Init` renumbered 3i+7;
  - `Init` reversed;
  - a synthetic file of 10 M one-node expressions in reverse order.
- **Memory.** Sampled peak memory stayed within ±2 % of the unpatched reader, the run-to-run spread.
- **Parse CPU.** Parse-only user CPU time was +4.3 %, +4.7 % and +9.1 % (mean of 2 runs; single pairings +2 to +11 %).
- **End to end.** `leanchecker` was within noise on the two `Init` layouts and +6.8 % on the synthetic file.
- **Limitations.** 2 runs per build, on a non-idle WSL2 host, with GCC only. No bound is claimed for other layouts, and no speed claim is made in either direction.

## Validation
- **Checker-level differential test.** 889 handcrafted, renumbered and random exports give byte-identical `leanchecker` output and exit codes from both builds.
- **Parser-level differential fuzz.**
  - 40,000 generated cases (two corpora from fixed seeds) were parsed in one process by the old reader and by the final commit's reader.
  - Every case gives the same constants or the same error string: 0 mismatches.
  - When the old copy is changed on purpose, the harness reports 1,819 and 10,074 mismatches.
  - This compares parse results, not checker acceptance. The generators and harness come from an independent AI-agent review, and they reproduce byte for byte.
- **The new test** passes on both toolchains.
  - It kills 7 of 8 mutants of the reader, including one that truncates indices mod 2^64.
  - The survivor pre-binds index 0 in the map instead of the array; it is behaviourally equivalent.
- **Not a proof.** These tests show no difference on the inputs tried. The argument for equivalence is the invariant in `OBJECTIONS.md` #2.
- **Upstream tests.** The `lake check`, `lake comparator`, `pkg/leanchecker` and `leanExportParse` tests pass.
- **Details.** [`evidence/MEASUREMENTS.md`](evidence/MEASUREMENTS.md) (results and method), [`PROVENANCE.md`](PROVENANCE.md) (which commit was measured, and what changed after) and [`OBJECTIONS.md`](OBJECTIONS.md).

## Related
- The writer-side change (`leanexport`) is independent of this one. See [`../leanexport-writer-indexset/`](../leanexport-writer-indexset/).

*AI assistance: the patch, scripts, measurements and these documents were prepared with Claude (Anthropic).*
