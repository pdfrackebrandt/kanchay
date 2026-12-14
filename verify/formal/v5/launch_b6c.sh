#!/bin/bash
# Kanchay v5.2 b6c launch (frozen set in v5/FROZEN_V5_HASHES.json). Phase 1: deterministic arm (v4i5b = code_eval_v5 without
# overlay) for all 25 in 4 lanes. Phase 2 (after ALL phase-1 runs, so system-wide repair installs cannot leak into the
# deterministic arm): repair arm (driver_v5.py) in 4 lanes. Resumable: finished ids are skipped.
echo 1000 > /proc/self/oom_score_adj 2>/dev/null
cd /workspace/rivendell/verify/formal
set -a; . /workspace/ecc-jobs/pantera.env; set +a
export VERIFY_R_PREFIX=/workspace/repro/renv VERIFY_PYTHON=/workspace/repro/pyenv/bin/python
export V4I2_TARGETS=/workspace/rivendell/verify/formal/v4i2/TARGETS_FROZEN.json
M=/workspace/rivendell/verify/formal/sets/code_heldout_b6c.json
O=/workspace/lean_eval/runs/b6c_v52; mkdir -p $O/det $O/rep $O/claims_det $O/claims_rep
IDS=$(python3 -c "import json;print(' '.join(str(r['id']) for r in json.load(open('$M'))['records']))")
D=/workspace/lean_eval/code/data_b6c
wait_res() { while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 4000 ] || [ $(df --output=avail -k / | tail -1) -lt 6000000 ]; do sleep 60; done; }
detlane() { for id in $IDS; do [ -f $O/det/$id.json ] && continue; mkdir $O/claims_det/$id 2>/dev/null || continue; wait_res
  [ -d $D/$id/pkg ] || python3 /workspace/lean_eval/exp/refetch_verify.py $M $id || { echo "$(date '+%F %T') VERIFY-FAIL $id"; continue; }
  echo "$(date '+%F %T') det start $id"; CODE_EVAL_WORK=/workspace/repro/infra_v5/work_det_b6c python3 v5/code_eval_v5.py run $M $O/det $id; echo "$(date '+%F %T') det end $id"; done; }
replane() { for id in $IDS; do [ -f $O/rep/$id.repair_summary.json ] && continue; [ -f $O/det/$id.json ] || continue; mkdir $O/claims_rep/$id 2>/dev/null || continue; wait_res
  echo "$(date '+%F %T') rep start $id"; python3 v5/driver_v5.py $M $O/det $O/rep $id; echo "$(date '+%F %T') rep end $id"; done; }
detlane > $O/lane_det1.log 2>&1 & detlane > $O/lane_det2.log 2>&1 & detlane > $O/lane_det3.log 2>&1 & detlane > $O/lane_det4.log 2>&1 & wait
echo "$(date '+%F %T') PHASE1DONE" >> $O/launch.log
replane > $O/lane_rep1.log 2>&1 & replane > $O/lane_rep2.log 2>&1 & replane > $O/lane_rep3.log 2>&1 & replane > $O/lane_rep4.log 2>&1 & wait
echo "$(date '+%F %T') ALLDONE" >> $O/launch.log
