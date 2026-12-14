"""Freeze Kanchay v5.3: sha256 of every v5_3 code/plan/launch/test file and every upstream file it imports (incl. the v5.2 freeze set
hash). Writes v5_3/FROZEN_V5_3_HASHES.json. Usage: python3 v5_3/freeze_v5_3.py"""
import glob, hashlib, json, os, time
H = os.path.dirname(os.path.abspath(__file__)); F = os.path.dirname(H); V = os.path.dirname(F)
mine = [f for f in sorted(glob.glob(os.path.join(H, "*"))) if os.path.isfile(f) and not f.endswith(("FROZEN_V5_3_HASHES.json", "DEV_VALIDATION_V5_3.md")) and "__pycache__" not in f]
up = [os.path.join(F, "v5", "FROZEN_V5_HASHES.json"), os.path.join(F, "v5", "TARGETS_B6C.json"), os.path.join(F, "v5", "repair_v5.py"), os.path.join(F, "v5", "code_eval_v5.py"),
      os.path.join(F, "v5", "paper_table_v5.py"), os.path.join(F, "sets", "code_heldout_b6c.json"), os.path.join(F, "code_eval.py"), os.path.join(F, "code_eval_v4i2.py"),
      os.path.join(F, "models.py"), os.path.join(V, "code_check.py"), os.path.join(V, "entry.py"), os.path.join(V, "sandbox.py")]
h = {os.path.relpath(f, F): hashlib.sha256(open(f, "rb").read()).hexdigest() for f in mine + up}
tot = hashlib.sha256(json.dumps(h, sort_keys=True).encode()).hexdigest()
json.dump({"version": "code-v5.3", "frozen": time.strftime("%Y-%m-%d %H:%M %Z"), "set_sha256": tot, "files": h}, open(os.path.join(H, "FROZEN_V5_3_HASHES.json"), "w"), indent=1)
print("FROZEN", tot[:12], len(h), "files")
