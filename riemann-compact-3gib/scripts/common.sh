# Sourced by the riemann-compact scripts. Must run inside an rl job (RL_HELD set).
# TOOLSET=master : the four existing master 451d44ed52 builds (pilot on master-written exports only;
#                  they reject every Lean <= 4.37 export at Acc.recOn, see PLAN.md section 3).
# TOOLSET=t436   : the v4.36.0 backport builds of PLAN.md section 4 (do not exist yet; names are proposals).
[ -n "${RL_HELD:-}" ] || { echo "run under rl run (see harness/RL.md)" >&2; exit 64; }
export LD_LIBRARY_PATH=$WORK/prefix/usr/lib/x86_64-linux-gnu   # prefix/lib does not exist
RC=$WS/riemann-compact; S=$RC/scripts
W=${W:-$WORK/riemann-compact}; mkdir -p "$W"
# never let a prototype test hook near a run (LEANCHECKER_P2_TEST_REWRITE overwrites the input)
for v in $(env | grep -o '^LEANCHECKER_P2_TEST_[A-Z_]*' || true); do unset "$v"; done
export LEANCHECKER_PHASES=1
unset LEANCHECKER_P2_TABLE
TOOLSET=${TOOLSET:-master}
case $TOOLSET in
master)
  BIN_base=$WORK/snap-cur-base/bin/leanchecker      # 451d44ed52 unmodified
  BIN_idt=$WORK/snap-cur-idt/bin/leanchecker        # 451d44ed52 + IdTable 8308b7ae2c
  BIN_p1=$WORK/envs/p1-r1/bin/leanchecker           # e52a658cdc, kind prototype
  BIN_p2=$WORK/envs/p2-r1/bin/leanchecker;;         # d00fad791f, kind prototype
t436)
  BIN_base=$WORK/envs/${ENV_B0:-rz436-b0}/bin/leanchecker    # v4.36.0 + checker fixes + #14896
  TIP=$WORK/envs/${ENV_TIP:-rz436-tip}/bin/leanchecker       # B0 + IdTable + P1 + P2
  BIN_idt=$TIP; BIN_p1=$TIP; BIN_p2=$TIP;;
*) echo "TOOLSET master|t436" >&2; exit 64;;
esac
BIN_ref436=$WORK/snap-436-base/bin/leanchecker        # v4.36.0 build (reference kernel, verdict only)
# config -> "ENVPREFIX|BINARY FLAGS"
cfg_cmd() { case $1 in
  base) echo "|$BIN_base";; idt) echo "|$BIN_idt";; p1) echo "|$BIN_p1 --drop-proofs";;
  p2) echo "|$BIN_p2 --two-pass";; p2d) echo "LEANCHECKER_P2_TABLE=dense|$BIN_p2 --two-pass";;
  ref436) echo "|$BIN_ref436";; *) echo "unknown config $1" >&2; return 1;; esac; }
cfg_bin() { local x; x=$(cfg_cmd "$1") || return 1; x=${x#*|}; echo "${x%% *}"; }
