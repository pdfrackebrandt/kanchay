#!/bin/bash
echo 1000 > /proc/self/oom_score_adj 2>/dev/null
cd /workspace/rivendell/verify/formal
export V4I2_TARGETS=$1 CODE_EVAL_WORK=$4 VERIFY_R_PREFIX=/workspace/repro/renv VERIFY_PYTHON=/workspace/repro/pyenv/bin/python
M=$2; O=$3; C=$5; CLEAN=$6; shift 6; mkdir -p $C $O
D=$(python3 -c "import json;print(json.load(open('$M'))['data_dir'])")
for id in "$@"; do
  [ -f $O/$id.json ] && continue
  mkdir $C/$id 2>/dev/null || continue
  while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 4000 ] || [ $(df --output=avail -k / | tail -1) -lt 6000000 ]; do sleep 60; done
  if [ ! -d $D/$id/pkg ] || [ "$CLEAN" = 1 ]; then
    python3 /workspace/lean_eval/exp/refetch_verify.py $M $id || { echo "$(date '+%F %T') VERIFY-FAIL $id"; continue; }
  fi
  echo "$(date '+%F %T') start $id"
  python3 code_eval_v4i5.py run $M $O $id
  echo "$(date '+%F %T') end $id"
  if [ "$CLEAN" = 1 ] && [ -f $O/$id.json ]; then
    s=$(du -sm $D/$id/pkg $CODE_EVAL_WORK/work_$id 2>/dev/null | awk '{t+=$1} END{print t}')
    rm -rf $D/$id/pkg $CODE_EVAL_WORK/work_$id
    echo "$(date '+%F %T') deleted $D/$id/pkg + $CODE_EVAL_WORK/work_$id (${s} MB; scored; sha256 in manifest; regenerable)" >> /workspace/lean_eval/runs/DISK_CLEANUP_10dec.log
  fi
  sleep 20
done
echo LANEDONE
