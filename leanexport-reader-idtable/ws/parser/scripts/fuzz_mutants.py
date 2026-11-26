"""Write the mutation-test files: the reader of COMMIT, mutated, inlined in front of the commit's test.

usage: fuzz_mutants.py REPO BASE COMMIT OUTDIR
Each OUTDIR/mut_<name>.lean is `src/LeanExport/Parse.lean` (made non-module) followed by
`tests/elab/leanExportParseIndexOrder.lean` without its import, both taken from COMMIT; M0_unpatched uses
the reader of BASE instead. A mutant is killed when `lean mut_<name>.lean` reports an error.
M0-M7 and their replacement strings are copied verbatim from the independent reviewer's mkmut.py;
M8 (indices reduced mod 2^64) is the reviewer's mut_M8_mod64 edit, expressed in the same way.
"""
import os, subprocess, sys

REPO, BASE, COMMIT, OUT = sys.argv[1:5]
def show(c, p):
    return subprocess.run(['git', '-C', REPO, 'show', f'{c}:{p}'], capture_output=True, text=True, check=True).stdout
src = show(COMMIT, 'src/LeanExport/Parse.lean')
base = show(BASE, 'src/LeanExport/Parse.lean')
test = show(COMMIT, 'tests/elab/leanExportParseIndexOrder.lean').replace("import LeanExport.Parse\n", "")
def strip(s):
    s = s.replace("module\n\nprelude\n","").replace("public import","import").replace("public structure","structure").replace("public def","def")
    return s
GET = "if h : i < t.dense.size then some t.dense[i] else t.sparse[i]?"
CON = "i < t.dense.size || t.sparse.contains i"
INS = "if i == dense.size then ⟨dense.push x, sparse⟩ else ⟨dense, sparse.insert i x⟩"
for s in (GET, CON, INS):
    assert src.count(s) == 1, s
MOD = "let i := i % 2^64; "
muts = {
 "M0_patched": src,
 "M0_unpatched": base,
 "M1_pureArray": src.replace(GET, "t.dense[i]?").replace(CON, "i < t.dense.size").replace(INS, "if i == dense.size then ⟨dense.push x, sparse⟩ else ⟨dense, sparse⟩"),
 "M2_containsNoSparse": src.replace(CON, "i < t.dense.size"),
 "M3_getNoSparse": src.replace(GET, "t.dense[i]?"),
 "M4_appendAnyIndex": src.replace(INS, "if i >= dense.size then ⟨dense.push x, sparse⟩ else ⟨dense, sparse.insert i x⟩"),
 "M5_containsStrict": src.replace(CON, "i < t.dense.size || (i > t.dense.size && t.sparse.contains i)"),
 "M6_getStrict": src.replace(GET, "if h : i < t.dense.size then some t.dense[i] else if i > t.dense.size then t.sparse[i]? else none"),
 "M7_noPrebound0": src.replace("nameMap : IdTable Lean.Name := { dense := #[.anonymous] }","nameMap : IdTable Lean.Name := { sparse := {(0, .anonymous)} }"),
 "M8_mod64": src.replace(GET, MOD + GET).replace(CON, MOD + CON).replace(INS, MOD + INS),
}
for k, v in muts.items():
    if k not in ("M0_unpatched", "M0_patched") and v == src: raise SystemExit(f"UNCHANGED {k}")
    open(os.path.join(OUT, f"mut_{k}.lean"), "w", encoding="utf-8", newline="\n").write(strip(v) + "\n" + test)
print(" ".join(sorted(muts)))
