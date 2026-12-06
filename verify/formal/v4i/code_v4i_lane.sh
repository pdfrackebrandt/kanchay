#!/bin/bash
# usage: code_v4i_lane.sh MANIFEST OUTDIR id1 id2 ...   (one record at a time; waits for RAM and disk)
cd /work/kanchay/verify/formal
export CODE_EVAL_WORK=/work/repro/formal_eval_work_v4i VERIFY_R_PREFIX=/work/repro/renv VERIFY_PYTHON=/work/repro/pyenv/bin/python
M=$1; O=$2; shift 2
for id in "$@"; do
  while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 1500 ] || [ $(df --output=avail -k / | tail -1) -lt 3000000 ]; do sleep 60; done
  echo "$(date '+%F %T') start $id"
  python3 code_eval_v4i.py run "$M" "$O" $id
  echo "$(date '+%F %T') end $id"
done
echo LANEDONE
