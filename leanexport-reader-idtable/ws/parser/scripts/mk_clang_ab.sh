#!/bin/bash
# The commands that produced the Clang pair of leanchecker binaries, collected into one script.
# Uses the nightly-2026-11-24 toolchain (its own lean, lake and clang 23) unpacked at $N; its
# src/lean/LeanChecker.lean and src/lean/LeanExport/Parse.lean equal master 451d44ed52's.
# PATCHED_PARSE = a patched src/LeanExport/Parse.lean (e.g. from the final commit).
set -euo pipefail
N=${N:-~/rhwork/nightly-2026-11-24/lean-4.38.0-nightly-2026-11-24-linux}; PP=${PATCHED_PARSE:?set PATCHED_PARSE}
for v in base idt; do P=~/rhwork/clang-ab/$v; mkdir -p $P/CkLE
  sed "s/^import LeanExport.Parse$/import CkLE.Parse/" $N/src/lean/LeanChecker.lean > $P/Main.lean
  printf "name = \"ckclang\"\ndefaultTargets = [\"leanchecker\"]\n\n[[lean_lib]]\nname = \"CkLE\"\n\n[[lean_exe]]\nname = \"leanchecker\"\nroot = \"Main\"\n" > $P/lakefile.toml
done
cp $N/src/lean/LeanExport/Parse.lean ~/rhwork/clang-ab/base/CkLE/Parse.lean
cp $PP ~/rhwork/clang-ab/idt/CkLE/Parse.lean
export LD_LIBRARY_PATH= PATH=$N/bin:/usr/bin:/bin
for v in base idt; do (cd ~/rhwork/clang-ab/$v && lake build -v); done
