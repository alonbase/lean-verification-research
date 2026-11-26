#!/bin/bash
# Configure (once) and build a lean4 tree (TREE=dir under ~/rhwork, default lean4) stage1 with user-prefix gmp/libuv. Usage: TREE=lean4-cur build_tree.sh [jobs]
set -uo pipefail
W=~/rhwork; P=$W/prefix/usr
J=${1:-6}
export CMAKE_PREFIX_PATH=$P
export CPATH=$P/include:$P/include/x86_64-linux-gnu
export LIBRARY_PATH=$P/lib/x86_64-linux-gnu
export LD_LIBRARY_PATH=$P/lib/x86_64-linux-gnu
export PKG_CONFIG_PATH=$P/lib/x86_64-linux-gnu/pkgconfig
T=${TREE:-lean4}; cd $W/$T
if [ ! -f build/release/CMakeCache.txt ]; then
  cmake --preset release -DCMAKE_PREFIX_PATH=$P 2>&1 | tail -25
fi
start=$(date +%s)
make -j$J -C build/release > $W/build_${T}_$(date +%s).log 2>&1; rc=$?; grep -E -B2 -A6 -i " error|fatal error" $(ls -t $W/build_${T}_*.log | head -1) | tail -40; ( exit $rc )
echo "BUILD_EXIT=$? seconds=$(( $(date +%s) - start ))"
