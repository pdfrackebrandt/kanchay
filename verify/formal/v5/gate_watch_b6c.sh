#!/bin/bash
# Applies the v5.2 launch gate (PLAN_V5_2.md) mechanically: waits for the pending dev repair-arm results (19866751 in
# /workspace/repro/v5dev/rep3b, 19614763 in /workspace/repro/v5dev/rep52c). Clean = final outcome not could-not-run and
# zero failed runs. If >= 1 clean: freeze v5.2 (freeze_v5.py), commit as "ecc research", launch b6c (launch_b6c.sh),
# record PIDs in NOTES_V5.md. If both finish with none clean: record "gate not met" and exit. Gives up after 6 h.
cd /workspace/rivendell/verify/formal
N=/workspace/release-prep/runtime-fix/NOTES_V5.md
V=/workspace/repro/v5dev
t0=$(date +%s)
while true; do
  res=$(python3 - <<'PY'
import json, os
out, pend = [], 0
for rid, d in (("19866751", "/workspace/repro/v5dev/rep3b"), ("19614763", "/workspace/repro/v5dev/rep52c")):
    s = os.path.join(d, rid + ".repair_summary.json")
    if not os.path.exists(s):
        pend += 1; continue
    j = json.load(open(os.path.join(d, rid + ".json"))); cc = json.load(open(os.path.join(d, rid + ".code_check.json")))
    bad = [r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0]
    clean = j.get("outcome") != "could-not-run" and not bad and bool(cc.get("runs"))
    out.append("%s:%s:%s" % (rid, j.get("outcome"), "clean" if clean else "not-clean"))
print(" ".join(out), "PENDING=%d" % pend, "CLEAN=%d" % sum(o.endswith(":clean") for o in out))
PY
)
  echo "$(date '+%F %T') $res" >> $V/gate_watch.log
  if echo "$res" | grep -q "CLEAN=[1-9]"; then
    python3 v5/freeze_v5.py >> $V/gate_watch.log 2>&1
    cd /workspace/rivendell && git add verify/formal/v5/FROZEN_V5_HASHES.json verify/formal/v5/*.py verify/formal/v5/*.md verify/formal/v5/launch_b6c.sh verify/formal/v5/gate_watch_b6c.sh && \
      git -c user.name="ecc research" -c user.email="ecc-research@users.noreply.github.com" commit -q -m "v5.2 FROZEN (gate met: $res); launching b6c" && cd verify/formal
    H=$(cd /workspace/rivendell && git log --oneline -1)
    mkdir -p /workspace/lean_eval/runs/b6c_v52
    setsid nohup bash v5/launch_b6c.sh </dev/null >> /workspace/lean_eval/runs/b6c_v52/launch.log 2>&1 &
    LP=$!; sleep 20
    { echo; echo "## $(date '+%F %T') b6c LAUNCHED by v5/gate_watch_b6c.sh (gate met: $res)"; echo "Frozen commit: $H"
      echo "launch_b6c.sh PID $LP (setsid nohup bash v5/launch_b6c.sh, cwd /workspace/rivendell/verify/formal)"
      echo "Lane processes now:"; ps -eo pid,args | grep -E "launch_b6c|code_eval_v5.py run .*code_heldout_b6c" | grep -v grep
      echo "Outputs: /workspace/lean_eval/runs/b6c_v52/{det,rep}; lane logs lane_det1-4.log, lane_rep1-4.log; launch.log"
      echo "Resume: rm stale claims_det/<id> or claims_rep/<id> dirs for ids without results, then rerun the same setsid nohup command (finished ids are skipped)."; } >> $N
    exit 0
  fi
  if echo "$res" | grep -q "PENDING=0"; then
    echo "$(date '+%F %T') gate NOT met ($res); v5.2 not frozen, b6c not launched" >> $N; exit 0
  fi
  [ $(( $(date +%s) - t0 )) -gt 21600 ] && { echo "$(date '+%F %T') gate watch gave up after 6 h ($res)" >> $N; exit 0; }
  sleep 120
done
