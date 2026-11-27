# lean-verification-research

Reproducible evidence for changes that reduce the resources needed to export and check Lean proofs. Each directory covers one contribution and stands alone: its own documents, scripts, raw records and checksums.

| Directory | Change | Code | Upstream status (26 Nov 2026) |
|---|---|---|---|
| [`leanexport-reader-idtable/`](leanexport-reader-idtable/) | The export **reader** (`LeanExport.Parse`) stores dense indices in arrays. It lowers the memory of `leanchecker --from-export`, `lake check --from-export` and `lake comparator`. | [`8308b7ae2c`](https://github.com/alonbase/lean4/commit/8308b7ae2c30144fba4955ede2da447dc301412f), branch `leanexport-reader-idtable` of `alonbase/lean4` | not yet proposed upstream |
| [`leanexport-writer-indexset/`](leanexport-writer-indexset/) | The exporter (**writer**, `leanexport`) deduplicates objects without a hash map entry per object. Reference only. | [`be2751c09e`](https://github.com/alonbase/lean4/commit/be2751c09e01666726a54ea165c2498f004799a1), branch `leanexport-writer-indexset` of `alonbase/lean4` | [lean4 issue 16705](https://github.com/leanprover/lean4/issues/16705), [lean4export PR 61](https://github.com/leanprover/lean4export/pull/61) |
| [`lake-check-reclaim/`](lake-check-reclaim/) | **Lake** (`lake check`, `lake comparator`) asks the allocator to release freed memory before launching the kernels. It removes the memory Lake retains from its own export parse while `leanchecker` runs. | [`patch/0001-lake-check-release-free-memory.patch`](lake-check-reclaim/patch/0001-lake-check-release-free-memory.patch), against lean4 master `451d44ed52` | [Lean issue #16860](https://github.com/leanprover/lean4/issues/16860) |

The two changes touch different files and can be reviewed and applied independently.

**Where to start (reader).**
- [`SUMMARY.md`](leanexport-reader-idtable/SUMMARY.md): one page with the change, its results and its cost.
- [`evidence/MEASUREMENTS.md`](leanexport-reader-idtable/evidence/MEASUREMENTS.md): all results, with the definitions of the metrics.
- [`README.md`](leanexport-reader-idtable/README.md): the file index and how to reproduce.

**Licence.**
- Apache-2.0 ([`LICENSE`](LICENSE)), the same licence as lean4.
- The fixtures in `leanexport-reader-idtable/ws/checker/fixtures/arena/` come from lean-kernel-arena, also Apache-2.0; see the `NOTICE` there.
- The patch and the git bundle contain lean4 source code.

**AI assistance.** The changes, scripts, measurements and documents were prepared with Claude (Anthropic).
