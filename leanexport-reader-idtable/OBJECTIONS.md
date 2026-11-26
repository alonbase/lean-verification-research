# Anticipated objections

Each objection is followed by the answer and the evidence in this bundle, or by an admission that it stands.

**1. "Use a plain `Array`; `leanexport` always writes dense indices."**
- That is true of `LeanExport.Basic`. On its output the sparse path is not taken.
- But the reader accepts any index order today, and an external test suite relies on that. `leanprover/lean-kernel-arena` (at `cb0665b7`) has `tests/other/sparse-name-index.ndjson` and `tests/other/level-index-out-of-order.ndjson`, both expected to be accepted. They are in `ws/checker/fixtures/arena/`, and they are accepted by both builds (`evidence/logs/diff_prod.log`).
- A pure array would reject them. The fallback is about ten lines.
- If the format is meant to promise dense in-order indices, the fallback can be removed. That is the maintainers' decision.

**2. "Is the behaviour really unchanged?"**
- **What changes.** Only the representation behind `getName`, `getLevel` and `getExpr` (`get?`) and behind the bound-twice checks in `addName`, `addLevel` and `addExpr` (`contains`). The error strings and the order of checks are unchanged.
- **Invariant** (stated in the docstring). Every sparse key is at least `dense.size`. `insert` is only reached after `contains` returned false, and only those three functions write the tables. Under the invariant, `get?` and `contains` give the same answers as the previous `HashMap` for every index.
- **Evidence.**
  - The new test passes on the unpatched and the patched toolchain.
  - 889 exports, handcrafted, renumbered and random, give byte-identical output and exit codes from both `leanchecker` builds (checker level).
  - 40,000 generated cases give the same `parseStream` result (same constants or same error string) from the old reader and from the final commit's reader, with 0 mismatches. This is parser level, and the harness is shown to detect a deliberate difference (`evidence/MEASUREMENTS.md`, `evidence/logs/fuzz.log`).
  - The new test kills 7 of 8 mutants of the reader, including one that truncates indices mod 2^64. The survivor is behaviourally equivalent.
  - None of this is a proof. The invariant above is the argument; the tests show no difference on the inputs tried.

**3. "Inputs that are not dense get worse."**
- **Measured.** On the layouts measured, memory was unchanged within ±2 %: `Init` renumbered 3i+7, `Init` reversed, and 10 M one-node expressions reversed. By construction, such indices go to the same `HashMap` as before, plus a small fixed overhead per table.
- **Not claimed.** A bound for every possible input is not claimed: capacity slack in the array and the map depends on the layout.
- **Where the saving is lost.** Once the array reaches an index already stored in the map, the array stops growing, so a file with an early swapped pair gets essentially no saving. Removing that limitation needs more code, for files `leanexport` does not write.
- **Not a hardening.** A crafted sparse file costs about what it did before; this change does not defend against hostile input.
- **Time: this objection partly stands.** Parsing these layouts took about 4–9 % more CPU time (mean of 2 runs; single pairings +2 to +11 %). End to end in `leanchecker` it was within noise on the `Init`-size layouts and about +7 % on the synthetic 10 M one-node file. These are 2 runs on a non-idle WSL2 host with GCC; see `evidence/MEASUREMENTS.md`. `leanexport` does not write these layouts.

**4. "Is the memory reduction real end to end?"**
- **Builds.** It was measured in `leanchecker`, `lake check` and `lake comparator` built from master `451d44ed` (GCC 13.3 release), unpatched and patched.
- **Metric.** The sampled peak of the run's cgroup `anon` counter, which counts each page once.
- **Results on the `Lean` export:**
  - `leanchecker` 1364 → 784 MiB;
  - `lake check` 2347/2353 → 1335/1348 MiB;
  - `lake comparator` 2169/2702 → 1353/1354 MiB.
- **Exact maxrss** of `leanchecker`: 1458/1457 → 878/875 MiB.
- **Clang.** A Clang 23 build of `leanchecker` gives 1359 → 779 MiB.
- **Where the gain shrinks.** After the change, the checker's peak appears to fall later than the parse, presumably in replay. So the end-to-end reduction (−43 %) is smaller than the parse-only one (−50 %).

**5. "What about speed?"**
- No speed claim is made. The machine was not idle and there were only two runs per configuration.

**6. "Why now, with kernel and replay changes in flight?"**
- `Parse.lean` is independent of the kernel. It is unchanged on current master, and the patch applies cleanly.
- The one open PR that edits `Parse.lean` (#16595) touches other functions, and this patch applies on top of it (`evidence/logs/upstream_check.log`).

**7. "con-leche and con-agua already have this."**
- They have the same table structure, and the issue credits them.
  - con-leche's `insert` also overwrites below the frontier, and its `bound` check skips the map when it is empty. Its proved laws are about its own variant.
- What is new is applying the structure to the reader used by the tools Lean ships, and measuring the effect there.

**8. "Overlap with #16705?"**
- None. #16705 is the writer (`leanexport`), and this is the reader. They are independent and do not conflict.

**9. "Does `push` copy the array?"**
- `insert` destructures the table, so the array stays uniquely referenced inside `modify`, as the previous map did.
- If it copied, parsing would be quadratic. The 14.4 M-line `Lean` export parses in about 31 s, and the parse-only times scale roughly linearly from `Init` to `Lean` (`raw/ladder.jsonl`).

**10. "Public API?"**
- Unchanged. Only `ExportedEnv` and `parseStream` are `public` in `Parse.lean`, and both are untouched. `IdTable` is not marked `public`.
