#!/bin/bash
# Compare the two measured toolchain snapshots file by file and classify every difference.
B=~/rhwork/snap-cur-base; I=~/rhwork/snap-cur-idt
echo "base SOURCE_COMMIT: $(cat $B/SOURCE_COMMIT)"; echo "idt  SOURCE_COMMIT: $(cat $I/SOURCE_COMMIT)"
echo "idt  SOURCE_DIFF.patch sha256: $(sha256sum < $I/SOURCE_DIFF.patch | cut -c1-64) (touches: $(grep '^+++ ' $I/SOURCE_DIFF.patch | cut -c7- | tr '\n' ' '))"
echo "files: base $(find $B/bin $B/include $B/lib -type f | wc -l), idt $(find $I/bin $I/include $I/lib -type f | wc -l)"
diff -rq $B/bin $I/bin; diff -rq $B/include $I/include; diff -rq $B/lib $I/lib
SMALL=$(mktemp)
echo "=== classification of differing files"
{ diff -rq $B/bin $I/bin; diff -rq $B/include $I/include; diff -rq $B/lib $I/lib; } | grep '^Files ' | awk '{print $2}' | sed "s|^$B/||" | while read f; do
  nb=$(cmp -l $B/$f $I/$f 2>/dev/null | wc -l); sb=$(stat -c %s $B/$f); si=$(stat -c %s $I/$f)
  case $f in
    *LeanExport/Parse*) k="the changed module";;
    *.trace|*.hash) k="Lake build trace/hash (records a dependency hash)";;
    *) if [ $sb = $si ] && [ $nb -lt 200 ]; then k="same size, $nb bytes differ: see dump below"; echo "$f" >> $SMALL
       else k="contains or links the changed module"; fi;;
  esac
  printf '%-60s size %10s -> %10s  differing bytes %8s  [%s]\n' "$f" $sb $si $nb "$k"
done
echo "=== dumps of the same-size files (printable bytes around the first and last differing offsets)"
while read f; do
  o=$(cmp -l $B/$f $I/$f | head -1 | awk '{print $1}'); l=$(cmp -l $B/$f $I/$f | tail -1 | awk '{print $1}')
  echo "--- $f: differing offsets $o..$l"
  for x in $o $l; do s0=$((x>40?x-40:0))
    echo "  base @$x: $(dd if=$B/$f bs=1 skip=$s0 count=80 2>/dev/null | tr -c '[:print:]' '.')"
    echo "  idt  @$x: $(dd if=$I/$f bs=1 skip=$s0 count=80 2>/dev/null | tr -c '[:print:]' '.')"
  done
done < $SMALL
echo "=== githash strings embedded (worktree build artefact, not a source difference)"
for s in $B $I; do echo "$(basename $s): $(LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu $s/bin/lean --githash)"; done
