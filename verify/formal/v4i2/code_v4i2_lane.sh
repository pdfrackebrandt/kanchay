#!/bin/bash
# usage: code_v4i2_lane.sh TARGETS MANIFEST OUTDIR WORK id...   (waits for >= 1.5 GB RAM and 3 GB disk per record)
cd /work/kanchay/verify/formal
export V4I2_TARGETS=$1 CODE_EVAL_WORK=$4 VERIFY_R_PREFIX=/work/repro/renv VERIFY_PYTHON=/work/repro/pyenv/bin/python
M=$2; O=$3; shift 4
for id in "$@"; do
  while [ $(awk '/MemAvailable/{print int($2/1024)}' /proc/meminfo) -lt 1500 ] || [ $(df --output=avail -k / | tail -1) -lt 3000000 ]; do sleep 60; done
  echo "$(date '+%F %T') start $id"; python3 code_eval_v4i2.py run "$M" "$O" $id; echo "$(date '+%F %T') end $id"
done
echo LANEDONE
