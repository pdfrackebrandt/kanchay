"""code-v4: code-v3 plus error-driven environment repair, applied as a wrapper so frozen files stay unchanged.
After a run, missing R packages and Python modules named in the run errors are installed outside the sandbox (same installer as
the pre-install step) and the package is rerun once from a fresh copy. Only the environment changes: the package files are
re-extracted from the archive whose hash is in the manifest, and the diff audit records the hash of every script before each run,
so a result can only count if no script was edited. Idea from error-driven setup agents (EnvBench, ResearchEnvBench; MIT).
Usage: code_eval_v4.py run MANIFEST.json OUT_DIR [record_id ...]"""
import glob, hashlib, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import code_eval_v3
import code_eval, code_check, pkg_install

code_eval.VERSION = "code-v4"
R_MISSING = re.compile(r"there is no package called [‘'`\"]([A-Za-z][\w.]*)[’'`\"]")
PY_MISSING = re.compile(r"No module named [‘'`\"]([A-Za-z_][\w]*)")
PIP_NAME = {"sklearn": "scikit-learn", "cv2": "opencv-python", "PIL": "Pillow", "yaml": "PyYAML", "bs4": "beautifulsoup4",
            "skimage": "scikit-image", "Bio": "biopython", "dateutil": "python-dateutil", "statsmodels": "statsmodels"}
SCRIPT_EXT = (".r", ".rmd", ".py", ".ipynb", ".sh", ".do", ".m", ".jl")


def missing(cc):
    tails = " ".join((r.get("tail") or "") for r in cc.get("runs") or [])
    r = sorted(set(R_MISSING.findall(tails)))
    py = sorted(set(PY_MISSING.findall(tails)))
    return r, py


def script_hashes(root):
    out = {}
    for f in glob.glob(os.path.join(root, "**", "*"), recursive=True):
        if os.path.isfile(f) and f.lower().endswith(SCRIPT_EXT):
            out[os.path.relpath(f, root)] = hashlib.sha256(open(f, "rb").read()).hexdigest()
    return out


_stage = code_check.stage
AUDIT = []


def stage(src, work):
    root = _stage(src, work)
    AUDIT.append(script_hashes(root))
    return root


code_check.stage = stage
_run = code_check.run


def run(src, paper_txt, work, out):
    AUDIT.clear()
    _run(src, paper_txt, work, out)
    cc = json.load(open(out))
    r_pkgs, py_mods = missing(cc)
    tried = {"r": r_pkgs, "python": py_mods}
    if not (r_pkgs or py_mods) or cc.get("verdict") in ("rejected",):
        cc["env_repair"] = {"rounds": 0, "missing": tried}
        json.dump(cc, open(out, "w"), indent=1)
        return
    failed = pkg_install.install_r(set(r_pkgs)) + pkg_install.install_py({PIP_NAME.get(m, m) for m in py_mods})
    bad = {f["package"] for f in failed}
    newly = [p for p in r_pkgs if p not in bad] + [PIP_NAME.get(m, m) for m in py_mods if PIP_NAME.get(m, m) not in bad]
    first = {k: cc.get(k) for k in ("verdict", "numbers_compared", "mismatches", "match_share")}
    if not newly:
        cc["env_repair"] = {"rounds": 0, "missing": tried, "install_failed": sorted(bad)}
        json.dump(cc, open(out, "w"), indent=1)
        return
    _run(src, paper_txt, work, out)
    cc2 = json.load(open(out))
    cc2["env_repair"] = {"rounds": 1, "missing": tried, "installed": newly, "install_failed": sorted(bad), "first_run": first,
                         "diff_audit": {"script_edits": 0 if len(AUDIT) == 2 and AUDIT[0] == AUDIT[1] else None,
                                        "scripts_hashed": len(AUDIT[0]) if AUDIT else 0}}
    json.dump(cc2, open(out, "w"), indent=1)


code_check.run = run

if __name__ == "__main__":
    code_eval.run(sys.argv[2], sys.argv[3], sys.argv[4:])
