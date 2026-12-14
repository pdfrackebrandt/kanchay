#!/usr/bin/env python3
"""Refuse to launch unless run/score/blind files match FROZEN_COREBENCH_HASHES.json."""
import hashlib, json, os, sys
H = os.path.dirname(os.path.abspath(__file__))
fz = json.load(open(os.path.join(H, "FROZEN_COREBENCH_HASHES.json")))
bad = [f for f, h in fz["sha256"].items() if hashlib.sha256(open(f if f.startswith("/") else os.path.join(H, f), "rb").read()).hexdigest() != h]
if bad: sys.exit("FROZEN HASH MISMATCH: %s" % bad)
print("freeze check OK (%d files)" % len(fz["sha256"]))
