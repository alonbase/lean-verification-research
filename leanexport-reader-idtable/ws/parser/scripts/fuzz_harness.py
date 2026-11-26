"""Write the parser-level differential harness (a Lean file run with `lean --run HARNESS CORPUS`).

usage: fuzz_harness.py REPO OLD_COMMIT NEW OUT.lean [sanity]
  OLD_COMMIT  the reader to compare against (lean4 master 451d44ed52), inlined and renamed `OldExport`.
  NEW         `toolchain`: the reader compiled into the toolchain that runs the harness
              (`LeanExport.parseStream`), exactly as in the independent review; or a commit, whose
              `src/LeanExport/Parse.lean` is inlined and renamed `NewExport`.
  sanity      pre-binds expression 3 in the old copy, so the harness must report mismatches.

For every case, both readers parse "{}\\n" + case from an in-memory stream. The outputs compared are the
full error string, or `constOrder` followed by kind, name, levelParams, type and value of every constant.
The comparison code (TAIL) is copied verbatim from the reviewer's mkdiff.py.
"""
import subprocess, sys

REPO, OLD, NEW, OUT = sys.argv[1:5]
SANITY = len(sys.argv) > 5 and sys.argv[5] == 'sanity'

def show(commit):
    return subprocess.run(['git', '-C', REPO, 'show', f'{commit}:src/LeanExport/Parse.lean'],
                          capture_output=True, text=True, check=True).stdout

def strip(s):  # as in the reviewer's mkdiff.py
    return (s.replace("module\n\nprelude\n", "").replace("public import", "import")
             .replace("public structure", "structure").replace("public def", "def"))

old = strip(show(OLD)).replace("LeanExport", "OldExport")
if SANITY:
    a = "exprMap : Std.HashMap Nat Lean.Expr := {}"
    assert old.count(a) == 1
    old = old.replace(a, "exprMap : Std.HashMap Nat Lean.Expr := { (3, .bvar 9) }")

TAIL = r"""

open Lean

def descr (env : Std.HashMap Name ConstantInfo) (order : Array Name) : String := Id.run do
  let mut out := s!"{order}\n"
  for n in order do
    let ci := env[n]!
    let kind := match ci with
      | .axiomInfo _ => "ax" | .defnInfo _ => "def" | .thmInfo _ => "thm" | .opaqueInfo _ => "op"
      | .quotInfo _ => "q" | .inductInfo _ => "ind" | .ctorInfo _ => "ctor" | .recInfo _ => "rec"
    out := out ++ s!"{kind} {ci.name} {ci.levelParams} {ci.type} {ci.value? (allowOpaque := true)}\n"
  return out

def runNew (input : String) : IO String := do
  let buf ← IO.mkRef { data := input.toUTF8 : IO.FS.Stream.Buffer }
  try
    let env ← LeanExport.parseStream (.ofBuffer buf)
    return descr env.constMap env.constOrder
  catch e => return s!"ERR {e}"

def runOld (input : String) : IO String := do
  let buf ← IO.mkRef { data := input.toUTF8 : IO.FS.Stream.Buffer }
  try
    let env ← OldExport.parseStream (.ofBuffer buf)
    return descr env.constMap env.constOrder
  catch e => return s!"ERR {e}"

def main (args : List String) : IO UInt32 := do
  let content ← IO.FS.readFile args[0]!
  let cases := content.splitOn "%%%\n"
  let mut bad := 0
  let mut ok := 0
  let mut errs := 0
  for c in cases do
    if c.isEmpty then continue
    let input := "{}\n" ++ c
    let a ← runOld input
    let b ← runNew input
    if a != b then
      bad := bad + 1
      if bad < 5 then IO.println s!"MISMATCH\n{c}\nold: {a}\nnew: {b}"
    else if a.startsWith "ERR" then errs := errs + 1 else ok := ok + 1
  IO.println s!"cases={cases.length} ok={ok} sameErr={errs} mismatch={bad}"
  return 0
"""

if NEW == 'toolchain':
    harness = "import LeanExport.Parse\n" + old + TAIL
else:
    new = strip(show(NEW)).replace("LeanExport", "NewExport")
    new = "\n".join(l for l in new.split("\n") if not l.startswith("import "))
    tail = TAIL.replace("LeanExport.parseStream", "NewExport.parseStream")
    assert tail != TAIL
    harness = "import LeanExport.Parse\n" + old + "\n" + new + tail
open(OUT, 'w', encoding='utf-8', newline='\n').write(harness)
