#!/bin/bash
# Launch the frozen CORE-Bench Hard TEST run (arm B headline; arm A after it). 2 lanes, ascending capsule size, disk >= 6 GB, ledger stop 250 USD.
set -e
cd /workspace/rivendell/verify/formal/v5
python3 freeze_check_corebench.py   # refuses to start if any frozen hash differs
mountpoint -q /mnt/kanchay_cb || sudo -n mount -t tmpfs -o size=4g,mode=1777,exec tmpfs /mnt/kanchay_cb
OUT=/workspace/corebench_work/test; mkdir -p $OUT
for L in 0 1; do
  setsid nohup bash -c "/workspace/repro/pyenv/bin/python run_corebench.py --blind /workspace/corebench_work/blind_test.json --ids all --arm B --out $OUT/B --min-free-gb 6 --sizes /workspace/corebench_work/capsule_sizes.json --lane $L/2 && /workspace/repro/pyenv/bin/python run_corebench.py --blind /workspace/corebench_work/blind_test.json --ids all --arm A --out $OUT/A --min-free-gb 6 --sizes /workspace/corebench_work/capsule_sizes.json --lane $L/2" > $OUT/lane$L.log 2>&1 < /dev/null &
  echo "lane $L pid $!"
done
