#!/bin/bash
# Applies the v5.3 launch gate (PLAN_V5_3.md addendum) mechanically: >= 1 of the dev packages 19614763 (already could-not-run), 19568729,
# 19866751 recovers cleanly (final outcome not could-not-run and zero failed runs). Regressions were checked before (21419250, 15044955).
# If so: launches launch_v5_3_b6c.sh with 2 lanes. If all three finished without a clean recovery: records "gate not met" and exits. Gives up after 8 h.
cd /workspace/rivendell/verify/formal
V=/workspace/repro/v53dev; t0=$(date +%s)
while true; do
  res=$(python3 - <<'PY'
import json, os
out, pend = [], 0
for rid in ("19614763", "19568729", "19866751"):
    d = "/workspace/repro/v53dev/rep"
    if not os.path.exists(os.path.join(d, rid + ".repair_summary.json")):
        pend += 1; continue
    j = json.load(open(os.path.join(d, rid + ".json"))); cc = json.load(open(os.path.join(d, rid + ".code_check.json")))
    bad = [r for r in cc.get("runs") or [] if r.get("rc") != 0 or (r.get("error_cells") or 0) > 0]
    out.append("%s:%s:%s" % (rid, j.get("outcome"), "clean" if j.get("outcome") != "could-not-run" and not bad and cc.get("runs") else "not-clean"))
print(" ".join(out), "PENDING=%d" % pend, "CLEAN=%d" % sum(o.endswith(":clean") for o in out))
PY
)
  echo "$(date '+%F %T') $res" >> $V/gate_watch_v53.log
  if echo "$res" | grep -q "CLEAN=[1-9]"; then
    LANES=2 setsid nohup bash v5_3/launch_v5_3_b6c.sh > /workspace/lean_eval/runs/b6c_v53_launch.out 2>&1 &
    echo "$(date '+%F %T') LAUNCHED b6c_v53 pid $!" >> $V/gate_watch_v53.log; exit 0
  fi
  if echo "$res" | grep -q "PENDING=0"; then echo "$(date '+%F %T') gate not met" >> $V/gate_watch_v53.log; exit 0; fi
  [ $(( $(date +%s) - t0 )) -gt 28800 ] && { echo "gave up" >> $V/gate_watch_v53.log; exit 0; }
  sleep 120
done
