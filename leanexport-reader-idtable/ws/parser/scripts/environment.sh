#!/bin/bash
# Record the measurement environment.
echo "kernel: $(uname -r)"; echo "os: $(. /etc/os-release; echo $PRETTY_NAME)"
echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2- | sed 's/^ //'), $(nproc) logical CPUs visible"
echo "memory: $(free -m | awk '/^Mem:/{print $2}') MiB total in the VM"
echo "gcc: $(gcc --version | head -1)"; echo "cmake: $(cmake --version | head -1)"
echo "cgroup v2 memory files in a user scope:"
systemd-run --user --quiet --scope bash -c 'd=/sys/fs/cgroup$(cut -d: -f3 /proc/self/cgroup); ls $d | grep "^memory\." | tr "\n" " "; echo; test -e $d/memory.peak && echo "memory.peak: present" || echo "memory.peak: absent (added in Linux 5.19)"'
B=~/rhwork/lean4-cur/build/release; echo "lean4 build: $(grep -E '^CMAKE_BUILD_TYPE:|^CMAKE_C_COMPILER:|^CMAKE_CXX_COMPILER:|^LEAN_MIMALLOC|^USE_MIMALLOC' $B/CMakeCache.txt | tr '\n' ' ')"
N=~/rhwork/nightly-2026-11-24/lean-4.38.0-nightly-2026-11-24-linux; echo "clang (nightly toolchain): $($N/bin/clang --version | head -1)"
echo "lean4 configure: cmake --preset release (build type empty in the cache, defaulted to Release by src/CMakeLists.txt)"
echo "effective runtime flags: $(grep CXX_FLAGS $B/stage1/runtime/CMakeFiles/leanrt_initial-exec.dir/flags.make)"
