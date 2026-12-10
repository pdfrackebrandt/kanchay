"""Freeze code-v4infra5b: hashes of the runner chain, shims, scorer, manifests, eligibility and tool versions.
Usage: python3 v4i5b/freeze_v4i5b.py OUT.json (run from verify/formal)."""
import hashlib, json, os, subprocess, sys
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
V = os.path.dirname(F)
FILES = ["formal/code_eval.py", "formal/code_eval_v2.py", "formal/code_eval_v3.py", "formal/code_eval_v4.py", "formal/code_eval_v4i.py",
         "formal/v2/rprofile_v2.R", "formal/v3/rprofile_v3_extra.R", "formal/v4i/sitecustomize_extra.py", "formal/v4i/freeze_v4i.py",
         "formal/v4i/score_v4i.py", "formal/code_eval_v4i2.py", "formal/v4i2/rprofile_v4i2.R", "formal/v4i2/targets.py", "formal/v4i2/paper_fetch.py", "formal/v4i2/negcontrol.py", "formal/v4i2/TARGETS_FROZEN.json", "formal/v4i2/PAPERS_INDEX_b1.json", "formal/v4i2/PAPERS_INDEX_b2.json", "formal/v4i2/freeze_v4i2.py", "formal/code_eval_v4i3.py", "formal/v4i3/rprofile_v4i3.R", "formal/v4i3/sitecustomize_v4i3.py", "formal/v4i3/eligibility_b3.py", "formal/v4i3/negsweep.py", "formal/v4i3/TARGETS_B3.json", "formal/v4i3/PAPERS_INDEX_b3.json", "formal/results/ELIGIBILITY_b3_v4i3.json", "formal/v4i3/freeze_v4i3.py", "formal/v4i3/DESIGN.md", "formal/v4i3/score_b3.py", "formal/v4i3/x2.py", "formal/v4i3/FROZEN_V4I3_HASHES.json", "formal/code_eval_v4i4.py", "formal/v4i4/rprofile_v4i4.R", "formal/v4i4/sitecustomize_v4i4.py", "formal/v4i4/dump_rdata.R", "formal/v4i4/freeze_v4i4.py", "formal/v4i4/eligibility_b4.py", "formal/v4i4/score_b4.py", "formal/v4i4/TARGETS_B4.json", "formal/v4i4/PAPERS_INDEX_b4.json", "formal/results/ELIGIBILITY_b4_v4i4.json", "formal/sets/code_heldout_b4.json", "formal/sets/code_selection_b4.json", "formal/v4i4/FROZEN_V4I4_HASHES.json", "formal/code_eval_v4i5.py", "formal/v4i5/rpkg_v4i5.py", "formal/v4i5/rprofile_v4i5.R", "formal/v4i5/freeze_v4i5.py", "formal/v4i5/score_v4i5.py", "formal/v4i5/lane_v4i5.sh", "formal/v4i5/fixtures/manifest.json", "formal/v4i5/FROZEN_V4I5_HASHES.json", "formal/code_eval_v4i5b.py", "formal/v4i5b/lane_v4i5b.sh", "formal/v4i5b/freeze_v4i5b.py", "formal/sets/code_heldout_b3.json", "formal/sets/code_heldout_b5.json", "formal/sets/b6_rule.json", "formal/results/HELDOUT40_CAUSES_10dec.md", "code_check.py", "pkg_install.py", "sandbox.py", "numdiff.py", "entry.py", "hygiene.py", "shims/sitecustomize.py",
         "shims/setwd_guard.R", "formal/sets/code_heldout.json", "formal/sets/code_heldout_b2.json", "formal/results/ELIGIBILITY_22nov.json",
         "formal/v2/eligibility.py", "formal/v2/interim.py", "formal/v2/final.py"]


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def ver(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=60).stdout.strip().splitlines()[0]
    except Exception as e:
        return "n/a " + type(e).__name__


out = {"version": "code-v4infra5b", "files": {f: sha(os.path.join(V, f)) for f in FILES if os.path.exists(os.path.join(V, f))},
       "missing": [f for f in FILES if not os.path.exists(os.path.join(V, f))],
       "tools": {"python": ver(["/workspace/repro/pyenv/bin/python", "--version"]), "R": ver(["/workspace/repro/renv/bin/R", "--version"]),
                 "pandoc": ver(["/workspace/repro/renv/bin/pandoc", "--version"]), "julia": ver(["/workspace/repro/infra_v4i/julia-1.10.10/bin/julia", "--version"]),
                 "pdflatex": ver(["pdflatex", "--version"]), "g++": ver(["g++", "--version"]), "bwrap": ver(["bwrap", "--version"]), "uv": ver(["uv", "--version"]), "debian": ver(["cat", "/etc/debian_version"])},
       "env": {"VERIFY_SB_MEM_GB": "12", "VERIFY_TIMEOUT": "7200", "nproc_extra": 4000, "swap_gb": 3,
               "VERIFY_R_PREFIX": "/workspace/repro/renv", "VERIFY_PYTHON": "/workspace/repro/pyenv/bin/python", "PPM": "https://packagemanager.posit.co/cran/__linux__/trixie/"}}
json.dump(out, open(sys.argv[1], "w"), indent=1)
print(len(out["files"]), "files hashed; missing", out["missing"])
