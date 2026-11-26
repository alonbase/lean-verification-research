# Provenance

## Commits

Only the final commit, `8308b7ae2c`, is published as a branch, `leanexport-reader-idtable` of `alonbase/lean4`. All five commits are in the git bundle described below.

| Commit | Tree | Author | What it is |
|---|---|---|---|
| `451d44ed52` | | upstream | lean4 master base. It is also the base of the measured builds. |
| `c2f5ecbd64` | `391143a09c` | placeholder `AUTHOR` | first version. **The measured patched build was built from this commit's `Parse.lean`**, and the independent code review was done on this commit. |
| `5732bc0de1` | `b30b6b6581` | placeholder `AUTHOR` | the review fixes (below). The code and test of every later commit are identical to it. |
| `efe5248d39` | `b30b6b6581` | AlonM `<39011515+alonbase@users.noreply.github.com>` | `5732bc0de1` re-authored (`git commit --amend --reset-author`) |
| `223cba5a4e` | `b30b6b6581` | AlonM | the same tree, commit message reworded (first change, below) |
| `8308b7ae2c` | `b30b6b6581` | AlonM `<39011515+alonbase@users.noreply.github.com>` | **final**, branch `submit/leanexport-parser-idtable`. The same tree, with the cost on non-dense exports disclosed in the message (second change, below). |

**Commit message changes after `5732bc0de1`. The code and test are unchanged.**
1. **`223cba5a4e`.**
   - The figure is now the sampled cgroup peak in MiB (1364 → 784 MiB), as in `SUMMARY.md`. Before, it was the process-tree figure in "MB" (1367 → 784).
   - "About 40 %" was dropped.
   - The absolute "use as much memory as before" was dropped.
2. **`8308b7ae2c`.** Added: "Exports whose indices do not extend the dense prefix keep their previous memory use and took about 4-9 % more CPU time to parse in our measurements."

**Files.**
- `patch/0001-leanexport-parser-idtable.patch` is `git format-patch -1` of `8308b7ae2c`.
- `patch/leanexport-parser-idtable.gitbundle` holds all five commits with their original hashes:
  - branch `submit/leanexport-parser-idtable`;
  - tags `review/idtable-c2f5ecbd64`, `review/idtable-5732bc0de1`, `review/idtable-efe5248d39` and `review/idtable-223cba5a4e`.

  Its only prerequisite is `451d44ed52`, which any lean4 clone has.
- To reproduce `provenance_check.sh` and `mutant_trunc64.sh`, which read those commits, run `git fetch <bundle> 'refs/*:refs/*'` in the lean4 worktree.

### What changed from `c2f5ecbd64` to `5732bc0de1`
The full diff and both commit messages are in `evidence/logs/provenance.log`.

1. **`src/LeanExport/Parse.lean`.** One docstring line changed. "…so every index order the reader accepted before is still accepted, with the same results." became "…so indices in any order and with gaps are accepted." lean4's `AGENTS.md` asks comments not to describe old behaviour. **The generated C of `LeanExport.Parse` is byte-identical** for the two versions (947,190 bytes), so the measured binaries correspond to the final code.
2. **`tests/elab/leanExportParseIndexOrder.lean`.**
   - The module docstring now names the >2^64 case.
   - The huge-index test now binds name 1 and name 2^64+1, and expressions 0 and 2^64, side by side, and uses all four. The old version bound only name 2^64+1 and expression 2^32.
   - With this change, an implementation that truncates indices mod 2^64 fails the test (`evidence/logs/mutant_trunc64.log`); before it, such an implementation passed.
3. **Commit message.** Rewritten to lean4's convention:
   - a first paragraph starting "This PR", no hard wrapping;
   - implementation details in the second paragraph;
   - the `Co-Authored-By` trailer kept.

## Measured binaries
- **Baseline snapshot.** `SOURCE_COMMIT` `451d44ed52…`.
- **Patched snapshot.** The same `SOURCE_COMMIT`, plus `SOURCE_DIFF.patch`, which equals `git diff 451d44ed52 c2f5ecbd64 -- src/LeanExport/Parse.lean` byte for byte (`evidence/logs/provenance.log`).
- **Comparison.** `evidence/logs/artifact_compare.log` compares the two snapshots file by file: 54,308 files each, 39 differing.

  | Differing files | Why |
  |---|---|
  | `lib/lean/LeanExport/Parse.*` and `lib/temp/LeanExport/Parse.*` | the changed module |
  | `libLeanExport.a`, `libLake_shared.so`, `bin/leanexport` | contain the changed module |
  | `*.trace` and `*.hash` | Lake's recorded hashes of the changed dependency |
  | `bin/lake` and `bin/leanchecker` (same size; 91 and 159 bytes differ) | relinked launchers: the GNU build-id, and in `lake` the order of entries in the dynamic string table |
  | `libleanrt.a`, `libleancpp.a`, `libleancpp_1.a` (same size; 39 bytes differ) | the embedded git hash string only (in `libleancpp` partly as instruction immediates) |
  | `libleanshared.so` (same size; 98 bytes differ) | the GNU build-id and the embedded git hash string |

  The log prints the differing bytes of every same-size file.

- **The git hash string.** The worktree build of the baseline recorded `ref: refs/heads/perf/leanexport-indexset`, a branch name, as its githash; the patched build recorded `451d44ed52…`. Both were built from `451d44ed52`. `lean --version` reflects that string, not a source difference.
- **Snapshots and probes.** `ws/parser/scripts/mk_snapshots.sh` contains the commands that made the snapshots and the parse-only probes. They were run interactively and are collected into the script here.

## Scripts: as run vs as bundled
- **Paths.** Machine-specific paths were replaced by variables:
  - the workspace root by `$WS` (Windows form `${WS_WIN}`);
  - the home directory by `/home/user`;
  - the login name and host name by `user` and `host`.

  `SCRUB.txt` describes the substitutions and counts them per file. Each scrubbed file was checked to contain the same digit sequence as the original, and every non-string field of the raw records is unchanged. Line endings were normalised to LF.
- **`treemem.py`.** The cgroup fields (`cg_*`) were added after the size ladder, hostile-layout and Clang runs and before the cgroup rerun. The addition only reads the cgroup's `memory.stat`; the other fields are computed exactly as before. `ladder.jsonl` and `clang.jsonl` therefore have no `cg_*` fields.
- **`run_ladder.sh`.** It gained an `R=` override for the output file, defaulting to the original path, before the cgroup rerun.
- **New scripts** written for this package: `mutant_trunc64.sh`, `tests_both.sh`, `provenance_check.sh`, `artifact_compare.sh`, `upstream_check.sh`, `environment.sh`, `mk_snapshots.sh` and `mk_clang_ab.sh`. The last two collect commands that were originally run interactively.
- **Superseded, not bundled.** Two helpers that applied the first version of the patch and fixed its docstring. The final patch is applied with `git am`.

## Upstream check (`evidence/logs/upstream_check.log`, 26 Nov 2026, 13:12 UTC)
- **Master.** Upstream lean4 master is `6c625aaacc` (12:39 UTC). It has no commits since `451d44ed52` touching `src/LeanExport`, `src/LeanChecker.lean` or `Lake/CLI/Check.lean`, and `Parse.lean` is unchanged. **The patch applies cleanly to current master.**
- **Open lean4 PRs.** All 763 open PRs were enumerated, and every PR's file list was fetched; 0 fetches failed.
  - Two of them edit `src/LeanExport/Parse.lean`, and neither touches its tables:
    - **#15656** ("chore: import less") has one hunk in the imports (lines 6–7);
    - **#16595** (feature flags for inductive declarations) has hunks in `parseInductInfo` (around lines 364 and 383).
  - This patch's hunks are at lines 34–118. **It applies cleanly on top of each of the two PRs' heads**: `752b604108` and `cb63311203`.
  - The other hits touch `LeanExport/Basic.lean`, `Lake/CLI/Check.lean`, `LeanChecker.lean`, the generated `stage0/stdlib/*.c`, or `tests/pkg/leanchecker` expectations.
- **Standalone `leanprover/lean4export`** (its reader is `Export/Parse.lean`):
  - Of its 6 open PRs, only #60 (huge `natVal` literals) touches the reader, and it does not touch the index tables.
  - Its last commit is `df81913eee` (14 Oct).
- **Searches.** Searches for reader-memory terms (`IdTable`, `parseStream`, "leanchecker memory", "export reader memory", "HashMap Nat Expr") found only #16705 (the writer side, same author) and the merged #14963 (linking `libLeanExport.a`). No equivalent proposal was found.
- **Not covered by this check.** Zulip, and closed PRs beyond the keyword searches.

## Self-containment check
`evidence/logs/diff_prod_from_bundle.log` comes from running `ws/parser/scripts/diff_prod.sh` from inside this bundle, with `WS` set to its `ws/`. The log is byte-identical to `evidence/logs/diff_prod.log`, the original run from the working directory.

## Parser-level fuzz and mutation evidence
- **Origin.** The independent review of `c2f5ecbd64` on 26 Nov 2026 was done by a separate Claude agent that had not seen the earlier reviews.
  - It wrote `mkdiff.py` and `mkdiff2.py`: two corpus generators with fixed seeds, plus the harness.
  - It wrote `mkmut.py`: mutants M0–M7, with M8 made by hand.
  - It ran them against the snapshot built from `c2f5ecbd64` (`snap-cur-idt`) and recorded the result counts in its report. The report is not in this bundle; its counts are reproduced below.
  - Its three scripts are in `ws/review/`, verbatim (sha256 in `evidence/logs/fuzz_provenance.log`).
- **Bundled versions.**
  - `ws/parser/scripts/fuzz_gen.py` holds the generator bodies verbatim, with only the output paths changed.
  - `fuzz_harness.py` and `fuzz_mutants.py` take the commits as arguments. The reviewer's scripts used the worktree's `HEAD~1` and `HEAD`, which were then `451d44ed52` and `c2f5ecbd64`.
  - `evidence/logs/fuzz_provenance.log` shows that, for those commits, the bundled scripts regenerate the reviewer's two corpora, harness, sanity harness and ten mutant files byte for byte.
- **Rerun** (`evidence/logs/fuzz.log`, made with `fuzz_diff.sh`):
  - Run A, in the reviewer's configuration, gives exactly the recorded counts.
  - Run B replaces the toolchain's reader with the final commit's `Parse.lean`, inlined from git.
  - The mutants are mutations of the final commit's reader, run against the final commit's test.

  The evidence therefore applies to the final published implementation directly, not only through the identical generated C noted above.
