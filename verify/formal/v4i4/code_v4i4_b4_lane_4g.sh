#!/bin/bash
# 4G variant (owner 23 Nov 20:15): per-id gate MemAvailable >= 4000 MB; oom_score_adj 1000 inherited by children.
# usage: code_v4i4_b4_lane.sh id1 id2 ...  frozen code-v4infra4 on fresh b4 (owner 23 Nov 19:03). Per id: atomic claim;
# RAM/disk guard; refetch + sha256-verify ONLY this package (refetch_verify.py); run; then delete its download and
# work dir (regenerable: sha256 in sets/code_heldout_b4.json), logged to DISK_CLEANUP_23nov.log.
echo 1000 > /proc/self/oom_score_adj 2>/dev/null  # our jobs die before other host processes
cd /work/kanchay/verify/formal
export V4I2_TARGETS=/work/kanchay/verify/formal/v4i4/TARGETS_B4.json CODE_EVAL_WORK=/work/repro/formal_eval_work_v4i4_b4 VERIFY_R_PREFIX=/work/repro/renv VERIFY_PYTHON=/work/repro/pyenv/bin/python
C=/work/lean_eval/runs/b4_claims; mkdir -p $C; LOG=/work/lean_eval/runs/DISK_CLEANUP_23nov.log; O=results/code_heldout_b4_code-v4infra4
D=/work/lean_eval/code/data_b4
for id in "$@"; do
  [ -f $O/$id.json ] && continue
  mkdir $C/$id 2>/dev/null || continue
  while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 4000 ] || [ $(df --output=avail -k / | tail -1) -lt 3000000 ]; do sleep 60; done
  echo "$(date '+%F %T') fetch $id"
  if ! python3 /work/lean_eval/exp/refetch_verify.py /work/kanchay/verify/formal/sets/code_heldout_b4.json $id; then echo "$(date '+%F %T') VERIFY-FAIL $id"; continue; fi
  echo "$(date '+%F %T') start $id"
  python3 code_eval_v4i4.py run sets/code_heldout_b4.json $O $id
  echo "$(date '+%F %T') end $id"
  if [ -f $O/$id.json ]; then
    s=$(du -sm $D/$id/pkg $CODE_EVAL_WORK/work_$id 2>/dev/null | awk '{t+=$1} END{print t}')
    rm -rf $D/$id/pkg $CODE_EVAL_WORK/work_$id
    echo "$(date '+%F %T') deleted $D/$id/pkg + $CODE_EVAL_WORK/work_$id (${s} MB; b4 package scored, result saved; download sha256 in sets/code_heldout_b4.json; regenerable)" >> $LOG
  fi
  sleep 30
done
echo LANEDONE
