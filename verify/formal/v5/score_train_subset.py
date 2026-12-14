#!/usr/bin/env python3
"""Score a train smoke/dev run: subset core_train.json to the given ids into a temp file, run score_corebench.py, delete temp."""
import json, os, subprocess, sys, tempfile
ids = sys.argv[1].split(","); ans = sys.argv[2]; out = sys.argv[3]
gt = [t for t in json.load(open("/workspace/corebench_work/core_train.json")) if t["capsule_id"] in ids]
fd, p = tempfile.mkstemp(suffix=".json"); os.close(fd)
try:
    json.dump(gt, open(p, "w"))
    subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "score_corebench.py"), p, ans, out], check=True)
finally: os.remove(p)
r = json.load(open(out))
for k, v in r["tasks"].items(): print(k, v)
