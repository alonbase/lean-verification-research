import LeanExport.Parse

/-! Parser-only probe: runs the toolchain's own `LeanExport.parseStream` (the code `leanchecker`
and `lake check` use) on a file and exits, so its peak is the parser's peak. -/
def main (args : List String) : IO UInt32 := do
  let [file] := args | IO.eprintln "usage: parseonly FILE"; return 2
  let t0 ← IO.monoMsNow
  let env ← IO.FS.withFile file .read fun h => LeanExport.parseStream (.ofHandle h)
  IO.println s!"PARSED consts={env.constOrder.size} parse_ms={(← IO.monoMsNow) - t0}"
  return 0
