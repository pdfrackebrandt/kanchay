#!/bin/bash
# Kanchay v5.3 b6c launch (frozen in v5_3/FROZEN_V5_3_HASHES.json). Phase 1: v5.3 deterministic arm for all 25, phase 2: v5.3
# repair arm (Pantera Qwen 3.8 27B -> Claude Sonnet), LANES lanes each (default 2). Resumable: finished ids are skipped.
# Resource gate: free disk >= 6 GB and MemAvailable >= 4000 MB before each package. Report: python3 v5_3/report_v5_3.py
# (columns: v5.2 det from runs/b6c_v52/det, v5.3 det, v5.3 rep). Never prints or stores any API key.
echo 1000 > /proc/self/oom_score_adj 2>/dev/null
cd /workspace/rivendell/verify/formal
set -a; . /workspace/ecc-jobs/pantera.env; set +a
export VERIFY_R_PREFIX=/workspace/repro/renv VERIFY_PYTHON=/workspace/repro/pyenv/bin/python
LANES=${LANES:-2}
TG=/workspace/rivendell/verify/formal/v5/TARGETS_B6C.json
M=/workspace/rivendell/verify/formal/sets/code_heldout_b6c.json
O=/workspace/lean_eval/runs/b6c_v53; mkdir -p $O/det $O/rep $O/claims_det $O/claims_rep
IDS=$(python3 -c "import json;print(' '.join(str(r['id']) for r in json.load(open('$M'))['records']))")
D=/workspace/lean_eval/code/data_b6c
wait_res() { while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 4000 ] || [ $(df --output=avail -k / | tail -1) -lt 6000000 ]; do sleep 60; done; }
detlane() { for id in $IDS; do [ -f $O/det/$id.json ] && continue; mkdir $O/claims_det/$id 2>/dev/null || continue; wait_res
  [ -n "$(ls -A $D/$id/pkg 2>/dev/null)" ] || python3 v5_3/refetch_verify_v5_3.py $M $id || { echo "$(date '+%F %T') VERIFY-FAIL $id"; continue; }
  echo "$(date '+%F %T') det start $id"; CODE_EVAL_WORK=/workspace/repro/infra_v5/work_det_b6c53 python3 v5_3/code_eval_v5_3.py run $M $O/det --targets $TG $id; echo "$(date '+%F %T') det end $id"; done; }
replane() { for id in $IDS; do [ -f $O/rep/$id.repair_summary.json ] && continue; [ -f $O/det/$id.json ] || continue; mkdir $O/claims_rep/$id 2>/dev/null || continue; wait_res
  echo "$(date '+%F %T') rep start $id"; python3 v5_3/driver_v5_3.py $M $O/det $O/rep $id --targets $TG; echo "$(date '+%F %T') rep end $id"; done; }
for n in $(seq 1 $LANES); do detlane > $O/lane_det$n.log 2>&1 & done; wait
echo "$(date '+%F %T') PHASE1DONE" >> $O/launch.log
for n in $(seq 1 $LANES); do replane > $O/lane_rep$n.log 2>&1 & done; wait
echo "$(date '+%F %T') ALLDONE" >> $O/launch.log
python3 v5_3/report_v5_3.py $O > $O/REPORT.txt 2>&1
