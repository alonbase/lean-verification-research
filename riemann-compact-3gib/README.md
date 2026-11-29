# `leanchecker --two-pass` on MIT's compact GRH solution export under a 3 GiB memory cap: reproduction package

**Status:** a reproduction package, assembled 29 Nov 2026. The binaries measured are research prototypes, not a Lean release and not a baseline.

Dates are 28–29 Nov 2026 (UTC). Every number is in this package unless it is tagged [MIT] (MIT's published page and logs, third party).

The prototype patches, measurements, and reproduction package were prepared with AI assistance from Claude (Anthropic).

## 1. Claim, exactly as measured
A prototype `leanchecker --two-pass --from-export` printed `Lean default kernel accepts the solution` (exit 0) on MIT's compact GRH solution export under a memory cap of 3072 MiB (3 GiB), with swap off.

- **Input:** `compact-solution.ndjson`, 5,172,274,528 bytes, sha256 `ab7b4223b9bd748a1aa68bdb63afb6d6264121fc834aadba7ba3d3796c32115b`.
  - This is the hash MIT publishes for the compact solution export.
  - The input's sha256 was taken outside the cap, before and after every run, and was unchanged.
- **At the 3072 MiB cap:** 2 accepting runs out of 2. Peak anonymous memory was 3005 and 3010 MiB.
- **Other caps:** the same binary also accepted at 3584 MiB once and at 4500 MiB three times. It was OOM-killed at 2800 MiB and at 2560 MiB, both times during replay, at about 1735 s.
- **Range of the true need:** on this machine it lies between 2800 and 3072 MiB.

## 2. What this checked, and what it did not
**Checked:** the solution export, with `leanchecker` only.
- `leanchecker --from-export` replays every declaration in the export into a fresh environment and has Lean's kernel check each one.
- It then checks that the quotient constants (`Quot`, `Quot.mk`, `Quot.lift`, `Quot.ind`) in the final environment match the export's.
- This is the "Lean default kernel" step that MIT also ran on this file [MIT]. The claim is about the memory needed for that step, and the verdict it printed.

**Not checked here.** These are part of MIT's separate `lake comparator --paranoid` check [MIT], which was not run:
- the comparison of the theorem statements against the challenge file;
- the axiom policy;
- the sandboxed project build;
- the other checkers.

`leanchecker` adds the declarations it is given, including any axioms, and does not judge which axioms are allowed.

**Provenance:** only that our copy has the published sha256 was checked (`input/fetch_compact.json`).

## 3. What was run
**Source.** The source is Lean v4.36.0 (`611c117bfaf7`) plus the 10 commits in `patches/`:
- **Upstream checker fixes, cherry-picked from master:** #15853, #16138, #16677, #16690, #16717 and #14896.
- **One context hunk:** the `LeanChecker.lean` hunk of #14362, needed so that #16690 applies.
- **Three research commits, which are not in any Lean release:**
  - the IdTable export reader (`patches/0008`, the reader change of issue #16784);
  - release of checked theorem values (`0009`);
  - the two-pass streaming reader (`0010`).

**Why a backport.** The file was written by Lean v4.35.0. Builds of Lean master from `451d44ed52` reject it at `Acc.rec`. Our guess at the cause, inferred from git and not verified, is #13851.

**Patch series.**
- `patches/0001…0010` is `git format-patch` of a message-only copy of the measured series `v4.36.0..41009f630f`. Every copied commit has exactly the tree of its original; only commit messages and metadata differ:
  - `0004` names the upstream author of the #14362 hunk;
  - `0008` and `0010` have message clean-ups;
  - the upstream commits are unchanged.

  Details are in `patches/SERIES.txt`.
- `scripts/verify_series.sh` applies the series to v4.36.0 in a throw-away index and compares the resulting tree with the source tree of the measured build (`24cd152689ea64f2ba858a322ee9e9fa233adad1`). The output is in `patches/TREE_CHECK.txt`: **TREE MATCH**.
- The commit hashes are not reproduced, because format-patch does not carry the committer.
- Authors, committers and commit trailers are listed as recorded in `patches/SERIES.txt`. The upstream commits carry their own co-author trailers; see that file.

**Binary.**
- leanchecker sha256 `8a30d1f78cd3eabf…`, libleanshared sha256 `9cde28e5ed02d6b4…` (`build/binary-sha256.txt`).
- It was built from a clean tree at `41009f630f`: `build/env-manifest-rz436-tip.json`, where `dirty_diff_sha256` is the hash of the empty diff.
- No binaries are included. A rebuild is not claimed to give the same binary hashes.

**What `--two-pass` does.**
- **Pass 1** scans the file without building expressions. It records, for each expression id, the declaration line of its last use (4 bytes per id). It also checks the conditions under which streaming gives the same verdict as the one-pass reader; otherwise it falls back to the one-pass reader.
- **Pass 2** reads the file again and replays each declaration line as soon as it is read. It releases the expressions whose last use has passed, and releases each theorem's value once the kernel has accepted it.
- **Pass 1's records are hints only.** Using an expression after its recorded last use, rebinding a released id, or a file that differs between the passes makes the run reject, never accept.

**Machine.** WSL2 Ubuntu 24.04, kernel 5.15, a 5929 MiB VM on a Windows 11 host, x86-64.
- **Per run:** one `systemd-run --user --scope` with `MemoryMax=<cap>`, `MemorySwapMax=0` and `OOMPolicy=continue`.
- **Sampling:** the scope's cgroup was sampled from outside every 0.1 s, so the anon peak is a sampled lower bound (maxrss of the clean run: 3107 MiB).
- **Clean repeat:** 29 Nov, 08:02–08:45 UTC, with no other heavy job running. Host free memory was at least 3.2 GB in every sample (`logs/host-pressure-window.log`).

## 4. Reproduce
1. **Input.**
   - Download `https://math.mit.edu/~drew/shortgrh/compact-solution.ndjson.zst` (664,051,500 bytes, sha256 `d558294b0c2c659b76118cc8af8aa24c42464a22e1c0180440fa46997a4518c3`).
   - Decompress it. The zstd window is 4 MiB, so no long-window option is needed.
   - Check the result:
     ```
     sha256sum compact-solution.ndjson   # ab7b4223b9bd748a1aa68bdb63afb6d6264121fc834aadba7ba3d3796c32115b
     chmod a-w compact-solution.ndjson
     ```
2. **Source.** In any clone of `leanprover/lean4` that has the tag `v4.36.0`:
   ```
   bash <this package>/scripts/verify_series.sh . <this package>/patches   # expect: TREE MATCH
   git switch --detach v4.36.0 && git am <this package>/patches/0*.patch   # run 29 Nov 2026, see below
   ```
   - The tested step is `verify_series.sh`, which applies the series with `git apply --cached` in a throw-away index.
   - Both lines were run on 29 Nov 2026: `git am` applied all 10 patches cleanly, and the resulting `HEAD^{tree}` equals the measured source tree (`24cd1526…`).
   - A clean stage1 build of that tree (step 3) succeeded. On the 20 MB and 1 GB prefixes its `--two-pass` accepts, with every streaming counter identical to the measured binary's on the same file (`logs/rebuild-check.log`).
   - The full-file result rests on the measured binary's runs (§5). The rebuilt binary was not run on the full file, and its `libleanshared.so` hash differs, which is expected without reproducible builds.
3. **Build.**
   - Run `cmake --preset release && make -j6 -C build/release`, the standard stage1 release build of v4.36.0. The binary is then `build/release/stage1/bin/leanchecker`.
   - Our build used offline copies of the dependency versions that v4.36.0 pins (mimalloc v3.4.5, CaDiCaL rel-2.1.2, leantar v0.1.20), and gmp and libuv from a user prefix.
4. **Run.** This is the command recorded in `results/clean-p2-3072.jsonl` (`cmd`), plus the phase markers. `LEANCHECKER_PHASES=1` only adds timing lines on stderr.
   ```
   unset LEANCHECKER_P2_TEST_REWRITE LEANCHECKER_P2_TEST_LIE LEANCHECKER_P2_TABLE
   sha256sum compact-solution.ndjson
   LEANCHECKER_PHASES=1 systemd-run --user --scope -p MemoryMax=3072M -p MemorySwapMax=0 -p OOMPolicy=continue -- \
     timeout --signal=KILL 6600 env <lean4>/build/release/stage1/bin/leanchecker --two-pass --from-export compact-solution.ndjson
   sha256sum compact-solution.ndjson
   ```
   - **Test hooks:** the prototype contains test hooks. `LEANCHECKER_P2_TEST_REWRITE` **overwrites the input file** between the passes, and `LEANCHECKER_P2_TEST_LIE` falsifies a hint. Keep them unset and the input read-only; the measuring scripts unset them (`scripts/common.sh`).
   - **Expected stdout:** `Lean default kernel accepts the solution`, exit 0.
   - **Expected stderr:**
     - `leanchecker two-pass: streaming (204583 declaration lines, 93313601 expressions, last-use table 373254404 bytes, live-keyed id table)`;
     - with the phase markers, also `PHASE p2 … blocks=204583 … peak_live=1337501 release_ops=214779532 live_at_end=0`.
5. **Measurement scripts.**
   - The chain is `scripts/ladder.sh` → `run_one.sh` → `measure.py` (start the scope, sample its cgroup, write the result line) and `summarize.py`.
   - They ran inside a local job lock (`RL_HELD`) and refer to `$WORK` and `$WS` (`SCRUB.txt`); set those, or adapt `common.sh`.

## 5. Results (this binary, the full file)
| cap (MiB) | verdict | peak anon (MiB) | wall (s) | sys (s) | start (UTC) | run directory |
|---|---|---|---|---|---|---|
| 4500 | accept | 3012 | 2634 | 45 | 28 Nov 18:14 | `runs/full-p2-r1-cap4500` |
| 4500 | accept | 3012 | 2820 | 54 | 28 Nov 19:02 | `runs/s2a-p2-r1-cap4500` |
| 4500 | accept | 3011 | 2701 | 46 | 28 Nov 22:15 | `runs/s2b-p2-r1-cap4500` |
| 3584 | accept | 3012 | 2810 | 55 | 28 Nov 23:00 | `runs/lad-p2-3584` |
| **3072** | **accept** | **3005** | 3530 ¹ | 227 ¹ | 28 Nov 23:47 | `runs/lad-p2-3072-loaded` |
| **3072** | **accept** | **3010** | **2585** | **40** | **29 Nov 08:02 (clean repeat)** | `runs/clean-lad-p2-3072` |
| 2800 | OOM kill | ≥ 2790 | 1741 | – | 29 Nov 01:17 | `runs/lad-p2-2800` |
| 2560 | OOM kill | ≥ 2554 | 1735 | – | 29 Nov 00:47 | `runs/lad-p2-2560` |

¹ Other processes were paging the Windows host during this run. The clean repeat at the same cap has normal sys time.

**Agreement between the passing runs:**
- All six have the same normalized output hash (`ab80602c…`).
- They have identical two-pass counters: 204,583 blocks, peak live 1,337,501, 214,779,532 releases, 0 live at the end.

**Context, not part of the claim:**
- **[MIT]** MIT's standalone v4.35.0 `leanchecker --from-export` run on this file used 7,336,716 kB maxrss (about 7.0 GiB) and took 33:05 wall time, on another machine. It is a different machine and Lean version, so no ratio is claimed.
- **Prefix comparison, measured** (declaration-aligned prefixes of the same file, cap 4500, one run each, `results/prefix-*.jsonl`). The base build is the same backport without the three research commits: commit `436a65e713`, built from a clean tree (`build/env-manifest-rz436-b0.json`). Its `bin/leanchecker` hash (`070581276b84…`) equals other builds' because that file is a thin launcher; the code is in `libleanshared.so` (`13931121c62a…`), so the manifest, not the launcher hash, is the provenance.

  | prefix | base | two-pass |
  |---|---|---|
  | 1 GB | 1576 MiB | 479 MiB |
  | 2 GB | 3076 MiB | 1500 MiB |

- **Speed: no claim.** Two-pass was the slowest configuration in each comparable run, but the size of the gap did not repeat across runs.

## 6. What sets the peak
Full analysis: `analysis/peak_timeline.md`, recomputed from the data in this package by `scripts/peak_timeline.py`.

**Two measures of the rise.** The figures below are measured from the start of the climb: the minimum anon in the 3 s after the preceding slow declaration ended (`peak_timeline.md`, "Overlay" section). The "top by rise" lines further down that file give +1833 … +2006 MiB for the same declaration. Those are measured from the anon sampled at the offset-corrected start of the declaration, which falls on either side of a ~160 MiB dip just before the climb. The two measures differ only in that starting point.

- **The peak is in one declaration.** In all six passing runs it falls inside the replay of one theorem, `span_range_crysComparison_pull_eq_top`, about 25–30 s of kernel time on a quiet host.
  - Anon is 999–1042 MiB when its check starts, and climbs steadily to 3005–3012 MiB. That is a rise of 1969–2010 MiB, 65–67 % of the peak.
  - **The OOM kills are consistent with the same climb.** They come 18.7 s (2560 cap) and 20.9 s (2800 cap) after the preceding slow declaration, `hasCrysComparison_chart`, ended.
  - On a quiet host, the passing runs reached 2554 MiB 17.7–20.1 s after that point, and 2790 MiB 20.8–24.5 s after it.
  - This attribution is inferred from the timeline, because the declaration that was cut off has no end marker.
- **The last-use table** (373,254,404 bytes = 356 MiB) is resident for the whole of pass 2, about 12 % of the peak.
- **One offline scan of the export** (`scripts/decl_scan.py`, `scripts/scan_post.py`; outputs `analysis/decl_scan.json`, `analysis/scan_post.json`, `analysis/decl_index_peak.tsv`) re-derives the prototype's last-use table and live-table size, and matches its counters. It places the peak declaration:
  - at declaration line 182,698 of 204,583 (byte 3,565,110,469);
  - with 31,852 new expression lines of its own (rank 378), so the rise is not the size of its term;
  - with 935,956 live ids while it is replayed.
- **Last-use distances:** 95.7 % of the ids (89,268,737) are last used by the declaration line they are bound for.
- **Same rise with another reader:** on the 2 GB prefix, the one-pass IdTable reader shows the same size of rise during replay (+974 MiB) as two-pass (+963 MiB, `Space.isAutomorphic_realConv`). That is consistent with the transient being the kernel's, not the reader's.

## 7. Limits
- **Prototype:** this is a prototype build; none of it is in a Lean release.
- **Scope of the verdict:** one accepting verdict shows agreement on this file only. It does not show that the two-pass reader is sound in general.
- **Memory figures:** they are for this VM and kernel (5.15), sampled every 0.1 s.
- **Cap brackets:** the failing caps (2800, 2560) rest on a single run each.
- **Pass digest:** the digest that binds the two passes to one file content is a 64-bit non-cryptographic hash.

## 8. Contents
- `patches/`: the series, `SERIES.txt` and `TREE_CHECK.txt`.
- `build/`: binary hashes, the commit list and the env manifest.
- `input/`: the download record, the input identity and the prefix identities.
- `results/`: one JSON line per run, with summaries.
- `runs/`: per run, `timeline.jsonl` (0.1 s cgroup samples), `stderr.txt` (phase and `slow_decl` markers), `stdout.txt` and `partial.json`.
- `logs/`: the host-memory monitor for the clean repeat, and that job's log and ledger line.
- `scripts/`: the measurement and analysis scripts.
- `analysis/`: the peak analysis.
- `SCRUB.txt`: how local paths and names were replaced, and the residual scan.
- `MANIFEST.sha256`: `sha256sum -c MANIFEST.sha256`.
