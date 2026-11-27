**Title:** `lake check` and `lake comparator` retain freed export memory during kernel checks

### Prerequisites

* [x] Check that your issue is not already filed: *searched on 27 Nov 2026. #16784 (the reader's dense index tables) mentions this retention in its Context paragraph but proposes a different change. #16657 is a different mimalloc issue (memory not being reused on Windows).*
* [x] Reduce the issue to a minimal, self-contained, reproducible test case: *`lake check --from-export` on the output of `leanexport Lean`. The patch includes a regression test for allocator reclamation.*
* [x] Test your test case against the latest nightly release: *reproduced on `nightly-2026-11-26` with its own export of `Lean`.*
  - *Uncapped: combined peak 2364 MiB; Lake held 998 MiB the whole time the kernel ran.*
  - *Under `MemoryMax=1800M`: 2 of 3 runs were OOM-killed (`lake` once, `leanchecker` once). The third passed, peaking at 1520 MiB, because Lake happened to retain only 146 MiB: the timing dependence described below.*
  - *The main measurements are on builds of master `451d44ed52`. The code involved is unchanged on master `0e511b3aa1` (27 Nov 2026), and the patch applies to it cleanly.*
* [ ] When reporting a perceived soundness bug: Does it affect `lake check --paranoid`? *Not applicable.*

### Description

On Linux/WSL2, Lake can retain about 1 GiB of anonymous memory from its preliminary export parse while the checker runs. On the `Lean` export, the combined sampled peak was 2,351–2,369 MiB in three unpatched runs and 1,566 MiB in a fourth. A best-effort allocator collection before starting the checker reduced the peak to 1,384–1,385 MiB in the initial patched runs.

In three additional alternating pairs, the first kernel started 2.6–5.8 seconds later with the patch. End-to-end wall time varied across pairs. The startup measurement covers the whole pre-kernel phase.

Lake parses the export to check the axiom policy and, in `lake comparator`, compare statements. The parsed environment becomes unreachable before `runKernels` starts the kernel processes. In the high-retention runs, mimalloc kept much of the freed memory resident while Lake waited for the checker.

**Proposed change** (about 20 lines):
- a new `Runtime.releaseFreeMemory : BaseIO Unit` in `Init/System/IO.lean`, next to `Runtime.forget`;
- implemented in `src/runtime/io.cpp` as `mi_collect(true)`, and a no-op without mimalloc;
- one call at the start of `runKernels`.

It changes no check, and nothing about what the kernels read.

### Context

None yet. (The related reader change, #16784, is discussed on Zulip in #lean4 dev, "~43% lower leanchecker/lake check memory on the Lean export".)

### Steps to Reproduce

1. Build Lean at `451d44ed52`. Put that toolchain on `PATH` and run `leanexport Lean > Lean.ndjson`.
2. From an empty directory, use the same toolchain and pass the absolute path to the export. For example, run `systemd-run --user --scope -p MemoryMax=1800M -p MemorySwapMax=0 -- lake check --from-export /absolute/path/to/Lean.ndjson`.

**Expected behavior.** The combined peak should be close to the checker’s own peak on this input (about 1,360 MiB of anonymous memory).

**Actual behavior.** The cgroup can OOM-kill Lake or the checker while both processes are resident. The amount of memory Lake retains varies between runs.

### Versions

`leanprover/lean4` master `451d44ed52` (`4.38.0-pre`); the patch also applies cleanly to master `0e511b3aa1` (27 Nov 2026). Ubuntu 24.04 (WSL2, 6 GiB VM), x86-64. GCC release builds with mimalloc v3.4.5.

### Additional Information

**Memory: `Lean` export** (823,583,439 bytes). Sampled peak of the run's cgroup `anon` counter, in MiB.

| `lake check --from-export` | unpatched | with the change |
|---|---|---|
| combined peak | 2351, 2369, 2365 in 3 of 4 runs; 1566 in the fourth | **1384, 1385** |
| Lake's memory while the kernel runs | 977–996 (190 in the low run) | **17–20** |

- With the change, the peak is the checker's own peak plus about 20 MiB.
- `Init` export: 1111 → 680. `Std` export: 1622 → 913.
- `lake comparator`, small challenge, solution `Lean`: 2339 → 1390.
- `lake comparator` with `Std` as challenge: 2222 → 1765. Here Lake holds both exports at once, and its own peak (1760) is above the checker's (1364), so the change removes only the overlap.

**Under a fixed limit** (`MemoryMax=1800M`, no swap, 3 runs each). We chose the cap in advance to test whether the runs would finish within that budget. `MemoryMax` applies to total cgroup memory. The table above reports sampled `anon`.
- **Master `451d44ed52`, unpatched:** 3 of 3 OOM-killed (`leanchecker` once, `lake` twice). **With the change:** 3 of 3 pass.
- **`nightly-2026-11-26`, unpatched** (its own export of `Lean`): 2 of 3 OOM-killed (`lake` once, `leanchecker` once). The third passed at 1520 MiB, with Lake retaining only 146 MiB. Uncapped, the same build peaked at 2364 MiB, with Lake at 998 MiB while the kernel ran.

The kernel's OOM records for every killed run are in the evidence, with the mapping from each record to its run.

**Time** (a small, noisy sample: 3 alternating pairs on a non-idle 6 GiB WSL2 VM, `Lean`, uncapped):
- **Wall time:** unpatched 211.78, 182.08, 180.04 s; with the change 187.74, 189.61, 182.99 s. No consistent difference: the pairs differ by −24.04, +7.53 and +2.95 s.
- **Time until the first kernel starts:** 35.7–47.1 s unpatched and 38.9–52.9 s with the change. In each pair the run with the change was later, by 5.8, 2.6 and 3.2 s. This interval covers the whole pre-kernel phase, so it does not isolate the cost of the call itself. The sampler recorded the first kernel process it observed.
- The same three pairs reproduce the memory result: peak 2298–2352 → 1396–1398 MiB; Lake during the kernel run 933–988 → 21–25 MiB.
- The earlier unpatched and patched timing samples were taken hours apart, so session drift limits their comparison. The raw runs remain in the evidence package.

**Relation to #16784.** The two changes are independent and complementary, but they don't add up exactly. On `Lean`:
- #16784 alone: about 2360 → 1347;
- this change alone: → 1385;
- both together: → 799–800.

Under an 1100 MiB cap, #16784 alone was OOM-killed in 2 of 3 runs (`lake` both times). The third passed because Lake happened to retain only 116 MiB. Both together passed 3 of 3.

**Limitations.**
- **Threads.** The parse, the free and the call all run on `main`'s thread today. A future multi-threaded reader would leave memory in its workers' caches, which this call cannot reach.
- **Platforms and allocator.** Measured only on Linux: Ubuntu 24.04 under WSL2 in a 6 GiB VM, with GCC release builds. These measurements use the bundled mimalloc 3.4.5. Results may vary with allocator version and purge settings. The proposed upgrade to mimalloc 3.6.1 (#16628) has yet to be tested on this workload. macOS and Windows were not measured.
- **Alternatives tried.**
  - Running Lake's checks in a separate short-lived process reaches the same memory floor, but needs far more code.
  - Setting `MIMALLOC_PURGE_DELAY=0` for Lake has the same effect today. Under `--inadvisably-no-sandbox`, though, the variable is passed on to every child.

**API.** `Runtime.releaseFreeMemory` sits next to `Runtime.forget` and `Runtime.markPersistent`, the existing public controls over the runtime's memory, and is documented as a best-effort hint. If maintainers prefer not to add public API, the same call could be kept private to Lake. No Lake-local runtime declaration exists today to follow as a precedent, though.

**Test.** A `tests/misc` shell test, modelled on `thread_stack_size_env.sh`. It passes under lean4's own `ctest` runner. It is Linux-only and skipped on sanitizer and non-mimalloc builds.
- It runs a small program with `MIMALLOC_PURGE_DELAY=600000`, which keeps freed memory resident unless it is forced out.
- The program allocates and frees about 380 MiB, and compares its own `RssAnon` readings as ratios.
- It passes 3 of 3 runs with the call, and fails 3 of 3 with the call removed.

Code and measurements: this directory (see README.md)

*AI assistance: the change, the test, the measurements and this text were prepared with Claude (Anthropic).*

### Impact

Add :+1: to [issues you consider important](https://github.com/leanprover/lean4/issues?q=is%3Aissue+is%3Aopen+sort%3Areactions-%2B1-desc). If others are impacted by this issue, please ask them to add :+1: to it.
