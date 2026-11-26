import subprocess, os, random
base = subprocess.run(["git","-C",os.path.expanduser("~/rhwork/lean4-cur"),"show","HEAD~1:src/LeanExport/Parse.lean"],capture_output=True,text=True).stdout
base = base.replace("module\n\nprelude\n","").replace("public import","import").replace("public structure","structure").replace("public def","def").replace("LeanExport","OldExport")
harness = "import LeanExport.Parse\n" + base + r"""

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
open(os.path.expanduser("~/rhwork/review/diffharness.lean"),"w").write(harness)
random.seed(12345)
HUGE=[2**64+1, 2**32, 2**64-1, 2**63]
def idx(n):
    r=random.random()
    if r<0.05: return random.choice(HUGE)
    return random.randint(0,n)
cases=[]
for _ in range(20000):
    L=random.randint(1,14); n=random.choice([3,5,8])
    lines=[]
    # sometimes a dense prefix first
    if random.random()<0.5:
        k=random.randint(0,4)
        for j in range(1,k+1): lines.append("{\"in\":%d,\"str\":{\"pre\":%d,\"str\":\"n%d\"}}"%(j,j-1,j))
        for j in range(1,k+1): lines.append("{\"il\":%d,\"succ\":%d}"%(j,j-1))
        for j in range(0,k): lines.append("{\"ie\":%d,\"sort\":%d}"%(j,j))
    for _ in range(L):
        t=random.random()
        if t<0.25:
            if random.random()<0.8: lines.append("{\"in\":%d,\"str\":{\"pre\":%d,\"str\":\"s%d\"}}"%(idx(n),idx(n),random.randint(0,3)))
            else: lines.append("{\"in\":%d,\"num\":{\"pre\":%d,\"i\":%d}}"%(idx(n),idx(n),random.randint(0,3)))
        elif t<0.4:
            k=random.random()
            if k<0.5: lines.append("{\"il\":%d,\"succ\":%d}"%(idx(n),idx(n)))
            elif k<0.75: lines.append("{\"il\":%d,\"max\":[%d,%d]}"%(idx(n),idx(n),idx(n)))
            else: lines.append("{\"il\":%d,\"param\":%d}"%(idx(n),idx(n)))
        elif t<0.75:
            k=random.random()
            if k<0.3: lines.append("{\"ie\":%d,\"sort\":%d}"%(idx(n),idx(n)))
            elif k<0.5: lines.append("{\"ie\":%d,\"bvar\":%d}"%(idx(n),random.randint(0,2)))
            elif k<0.7: lines.append("{\"ie\":%d,\"app\":{\"fn\":%d,\"arg\":%d}}"%(idx(n),idx(n),idx(n)))
            elif k<0.85: lines.append("{\"ie\":%d,\"forallE\":{\"name\":%d,\"type\":%d,\"body\":%d,\"binderInfo\":\"default\"}}"%(idx(n),idx(n),idx(n),idx(n)))
            else: lines.append("{\"ie\":%d,\"const\":{\"name\":%d,\"us\":[%d]}}"%(idx(n),idx(n),idx(n)))
        else:
            k=random.random()
            if k<0.6: lines.append("{\"axiom\":{\"name\":%d,\"levelParams\":[],\"type\":%d,\"isUnsafe\":false}}"%(idx(n),idx(n)))
            else: lines.append("{\"thm\":{\"name\":%d,\"levelParams\":[%d],\"type\":%d,\"value\":%d,\"all\":[%d]}}"%(idx(n),idx(n),idx(n),idx(n),idx(n)))
    if random.random()<0.5: random.shuffle(lines)
    cases.append("\n".join(lines)+"\n")
open(os.path.expanduser("~/rhwork/review/cases.txt"),"w").write("%%%\n".join(cases))
