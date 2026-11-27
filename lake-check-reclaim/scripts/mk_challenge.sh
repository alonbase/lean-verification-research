#!/bin/bash
# Make the small challenge export used for the `lake comparator` runs: `Init` restricted to the targets
# Lake's comparator compares (the builtin Quot constants, the theorem `Nat.add_comm`, the permitted
# axioms and the kernel primitives). A full export such as `Lean` contains all of these with
# identical definitions, so it serves as the solution.
# usage: TOOLCHAIN_DIR=... scripts/mk_challenge.sh OUT.ndjson
set -euo pipefail
: "${TOOLCHAIN_DIR:?set TOOLCHAIN_DIR to the toolchain whose leanexport should be used}"
T=(Quot Quot.mk Quot.lift Quot.ind Nat.add_comm propext Quot.sound Classical.choice
   Nat.add Nat.sub Nat.mul Nat.pow Nat.gcd Nat.div Nat.mod Nat.beq Nat.ble Nat.land Nat.lor Nat.xor
   Nat.shiftLeft Nat.shiftRight String.ofList Char.ofNat List eagerReduce Nat String String.mk Char
   optParam autoParam semiOutParam outParam)
PATH=$TOOLCHAIN_DIR/bin:/usr/bin:/bin leanexport Init -- "${T[@]}" > "$1"
sha256sum "$1"
