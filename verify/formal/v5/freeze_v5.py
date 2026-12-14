"""Freeze Kanchay v5: sha256 of every v5 code/plan file, the b6b manifest and the b6b paper targets, plus the v4i5b frozen set
it imports. Writes v5/FROZEN_V5_HASHES.json. Usage: python3 v5/freeze_v5.py"""
import glob, hashlib, json, os, time
H = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(H)
files = sorted(glob.glob(os.path.join(H, "*.py")) + [os.path.join(H, "PLAN_V5.md"), os.path.join(H, "PLAN_V5_1.md"), os.path.join(H, "PLAN_V5_2.md"),
               os.path.join(H, "TARGETS_B6C.json"), os.path.join(H, "launch_b6c.sh"), os.path.join(F, "sets", "code_heldout_b6c.json"),
               os.path.join(F, "code_eval.py"), os.path.join(os.path.dirname(F), "code_check.py"), os.path.join(os.path.dirname(F), "entry.py"),
               os.path.join(F, "code_eval_v4i5b.py"), os.path.join(F, "code_eval_v4i5.py"), os.path.join(F, "v4i2", "targets.py"),
               os.path.join(F, "v4i2", "paper_fetch.py"), os.path.join(F, "models.py")])
files = [f for f in files if not f.endswith("freeze_v5.py")] + [os.path.join(H, "freeze_v5.py")]
h = {os.path.relpath(f, F): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in files}
tot = hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()
json.dump({"version": "code-v5.2", "frozen": time.strftime("%Y-%m-%d %H:%M %Z"), "set_sha256": tot, "files": h}, open(os.path.join(H, "FROZEN_V5_HASHES.json"), "w"), indent=1)
print("FROZEN", tot[:12], len(h), "files")
