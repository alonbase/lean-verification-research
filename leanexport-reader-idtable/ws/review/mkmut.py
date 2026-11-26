import sys, re, subprocess, os
src = open(os.path.expanduser("~/rhwork/lean4-cur/src/LeanExport/Parse.lean")).read()
base = subprocess.run(["git","-C",os.path.expanduser("~/rhwork/lean4-cur"),"show","HEAD~1:src/LeanExport/Parse.lean"],capture_output=True,text=True).stdout
test = open(os.path.expanduser("~/rhwork/lean4-cur/tests/elab/leanExportParseIndexOrder.lean")).read().replace("import LeanExport.Parse\n","")
def strip(s):
    s = s.replace("module\n\nprelude\n","").replace("public import","import").replace("public structure","structure").replace("public def","def")
    return s
GET = "if h : i < t.dense.size then some t.dense[i] else t.sparse[i]?"
CON = "i < t.dense.size || t.sparse.contains i"
INS = "if i == dense.size then ⟨dense.push x, sparse⟩ else ⟨dense, sparse.insert i x⟩"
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
}
for k,v in muts.items():
    if k!="M0_unpatched" and k!="M0_patched" and v==src: print("UNCHANGED", k)
    open(os.path.expanduser(f"~/rhwork/review/mut_{k}.lean"),"w").write(strip(v)+"\n"+test)
