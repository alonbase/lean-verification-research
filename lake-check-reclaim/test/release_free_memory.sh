# `Runtime.releaseFreeMemory` must return memory that has been freed but is still held by the
# allocator. With `MIMALLOC_PURGE_DELAY` set very high, mimalloc keeps freed memory resident unless
# it is forced to return it, which makes the control below deterministic; `mi_collect(true)` still
# forces the purge. Only ratios of the process's own `RssAnon` readings are compared.

# `/proc/self/status` is Linux-only; the call is a no-op without mimalloc, and sanitizer builds
# do not use mimalloc.
[[ "$OSTYPE" == linux* ]] || exit 0
[[ "$(leanc --print-cflags)" != *-fsanitize* ]] || exit 0
grep -q '^#define LEAN_MIMALLOC' "$BUILD_DIR/include/lean/config.h" || exit 0

cat > "$TMP_DIR/main.lean" <<'EOF'
def rssAnonKiB : IO Nat := do
  for l in (← IO.FS.readFile "/proc/self/status").splitOn "\n" do
    if l.startsWith "RssAnon:" then
      if let some n := ((l.drop 8).trimAscii.toString.takeWhile Char.isDigit).toNat? then
        return n
  throw <| .userError "no RssAnon in /proc/self/status"

@[noinline] def build (n : Nat) : IO (Array (List Nat)) := do
  let mut a := #[]
  for i in [0:n] do
    a := a.push (List.replicate 8 i)
  return a

def main : IO UInt32 := do
  let base ← rssAnonKiB
  let a ← build 2000000
  let alive ← rssAnonKiB
  if a.size != 2000000 then return 3
  -- `a` is dead from here on
  let freed ← rssAnonKiB
  Runtime.releaseFreeMemory
  let after ← rssAnonKiB
  let alloc := alive - base
  if alloc < 131072 then
    IO.println s!"allocation too small: {alloc} KiB"; return 1
  if 2 * (freed - base) < alloc then
    IO.println s!"control failed: freed memory already returned ({freed - base} of {alloc} KiB)"; return 1
  if 5 * (after - base) > alloc then
    IO.println s!"still resident after Runtime.releaseFreeMemory: {after - base} of {alloc} KiB"; return 1
  IO.println "ok"
  return 0
EOF

lean --root="$TMP_DIR" --c="$TMP_DIR/main.c" "$TMP_DIR/main.lean" || fail "Failed to compile main.lean"
LEANC_SHARED_ARGS=(-leanshared -lleanshared -Wl,-rpath,"$BUILD_DIR/lib/lean")
leanc ${LEANC_OPTS-} -o "$TMP_DIR/main" "$TMP_DIR/main.c" "${LEANC_SHARED_ARGS[@]}" \
  || fail "Failed to compile main.c"

out="$(MIMALLOC_PURGE_DELAY=600000 "$TMP_DIR/main" 2>&1)" || fail "$out"
[[ "$out" == "ok" ]] || fail "unexpected output: $out"
