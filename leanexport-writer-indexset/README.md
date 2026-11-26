# leanexport writer: `IndexSet` (reference only)

The writer-side change: `LeanExport.IndexSet` in `leanexport`. It was published before this repository existed, and its material lives where it was published. This directory only points to it.

- **Issue.** [lean4 issue 16705](https://github.com/leanprover/lean4/issues/16705), with the patch embedded, the measurements and the checklist.
- **Code.**
  - Commit [`be2751c09e`](https://github.com/alonbase/lean4/commit/be2751c09e01666726a54ea165c2498f004799a1), branch `leanexport-writer-indexset` of `alonbase/lean4`, on lean4 master `4e48c961a3`.
  - Its diff is identical to the patch in the issue: same `git patch-id`.
- **Standalone port.** [lean4export PR 61](https://github.com/leanprover/lean4export/pull/61).
- **Discussion.** [Zulip, #lean4 dev › Reducing memory overhead in leanexport](https://leanprover.zulipchat.com/#narrow/channel/341532-lean4-dev/topic/Reducing.20memory.20overhead.20in.20leanexport/near/643436332).

**Relation to the reader change** in [`../leanexport-reader-idtable/`](../leanexport-reader-idtable/):
- The two changes touch different files and are independent.
- Each applies alone to lean4 master `6c625aaacc`, and the reader change also applies on top of this one.
