#!/bin/bash
# start a b4 lane only when MemAvailable >= 4000 MB and disk >= 3.5 GB (owner 23 Nov 20:15; replaces b4_lane2_starter.sh)
echo 1000 > /proc/self/oom_score_adj 2>/dev/null
while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 4000 ] || [ $(df --output=avail -k / | tail -1) -lt 3670000 ]; do sleep 120; done
echo "$(date '+%F %T') starting b4 lane (4G gate)"
exec /work/lean_eval/exp/code_v4i4_b4_lane_4g.sh "$@"
