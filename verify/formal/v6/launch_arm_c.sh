#!/bin/bash
set -e
cd /workspace/rivendell/verify/formal/v6
/workspace/repro/pyenv/bin/python - <<'PY'
import hashlib, json, sys
f = json.load(open("FROZEN_ARM_C_HASHES.json"))
P = {"corebench_work/": "/workspace/corebench_work/", "v6/": "", "v5/": "../v5/", "sets/": "../sets/", "v4i2/": "../v4i2/", "code_check.py": "../../code_check.py"}
bad = []
for k, h in f["files"].items():
    p = next((v + k[len(a):] if a.endswith("/") else v) for a, v in P.items() if k.startswith(a))
    if hashlib.sha256(open(p, "rb").read()).hexdigest() != h: bad.append(k)
if bad: sys.exit("FROZEN HASH MISMATCH: %s" % bad)
print("frozen hashes OK", f["set_sha256"][:12])
PY
OUT=/workspace/corebench_work/test/C; mkdir -p $OUT
for L in 0 1 2 3; do
  setsid nohup /workspace/repro/pyenv/bin/python agent_corebench.py --blind /workspace/corebench_work/blind_test.json --ids all --out $OUT --sizes /workspace/corebench_work/capsule_sizes.json --lane $L/4 --min-free-gb 6 > /workspace/corebench_work/test/C_lane$L.log 2>&1 < /dev/null &
  echo "lane $L pid $!"; sleep 20
done

