#!/bin/bash
# Export ladder with the baseline toolchain (the parser patch does not touch the exporter).
set -eo pipefail
S=~/rhwork/snap-cur-base; O=~/rhwork/prod/exports; mkdir -p $O
export PATH=$S/bin:/usr/bin:/bin LD_LIBRARY_PATH=~/rhwork/prefix/usr/lib/x86_64-linux-gnu
for m in Init Std Lean; do
  [ -s $O/$m.ndjson ] && continue
  /usr/bin/time -f "$m export: %e s maxrss=%M KB" leanexport $m > $O/$m.ndjson
  echo "$m $(stat -c %s $O/$m.ndjson) bytes $(wc -l < $O/$m.ndjson) lines md5=$(md5sum < $O/$m.ndjson | cut -c1-12)"
done
