"""How many planted-fault packages get a clean top tier, and how many correct ones are flagged.

Official counts use the six Python packages (always runnable under VERIFY_PYTHON).
When Rscript is available, the six R copies are also run and printed as information only.
Clean top tier: code.json tier == "reproduced+invariant" once that field exists,
otherwise a reproduced verdict (the situation before invariant checks).
"""
import json, os, sys, tempfile, shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIX = HERE / "fixtures" / "known_truth"
FAULTY = ["hardcoded_py", "lag_unsorted_py", "threshold_py", "ignore_data_py"]
CORRECT = ["ols_correct_py", "fe_correct_py"]
R_FAULTY = ["hardcoded_r", "lag_unsorted_r", "threshold_r", "ignore_data_r"]
R_CORRECT = ["ols_correct_r", "fe_correct_r"]

def default_python():
    cand = os.environ.get("VERIFY_PYTHON") or "/work/repro/pyenv/bin/python"
    return cand if os.path.isfile(cand) else sys.executable

def find_rscript():
    for p in (os.environ.get("VERIFY_R_PREFIX", ""), "/work/repro/renv/bin", "/usr/bin", "/usr/local/bin"):
        cand = os.path.join(p, "Rscript") if p else ""
        if cand and os.path.isfile(cand):
            return cand
    return shutil.which("Rscript")

def prepare_env():
    """Point the code check at the toolchain prefixes the sandbox can re-expose."""
    os.environ.setdefault("VERIFY_PYTHON", default_python())
    rs = find_rscript()
    if rs:
        prefix = str(Path(rs).resolve().parent.parent)  # .../renv
        os.environ.setdefault("VERIFY_R_PREFIX", prefix)
        rlib = os.path.join(prefix, "lib", "R", "library")
        if os.path.isdir(rlib):
            os.environ.setdefault("R_LIBS", rlib)
            os.environ.setdefault("R_LIBS_USER", rlib)
        bindir = str(Path(rs).parent)
        path = os.environ.get("PATH", "")
        if bindir not in path.split(os.pathsep):
            os.environ["PATH"] = bindir + os.pathsep + path

def load_code_check():
    prepare_env()
    sys.path.insert(0, str(HERE))
    import code_check
    # import-time PY may have been computed before prepare; keep it aligned
    code_check.PY = os.environ["VERIFY_PYTHON"]
    return code_check

def clean(code):
    if code.get("tier"):
        return code["tier"] == "reproduced+invariant"
    return code.get("verdict") == "reproduced"

def run_one(code_check, name):
    src = FIX / name
    work = tempfile.mkdtemp(prefix="planted_")
    paper = os.path.join(work, "paper.txt")
    open(paper, "w").write("x")
    out = os.path.join(work, "code.json")
    try:
        code_check.run(str(src), paper, os.path.join(work, "stage"), out)
        return json.load(open(out))
    finally:
        shutil.rmtree(work, ignore_errors=True)

def counts(code_check, faulty, correct):
    rows = {}
    n_faulty_clean = n_correct_flagged = 0
    for name in faulty:
        r = run_one(code_check, name)
        rows[name] = r
        if clean(r):
            n_faulty_clean += 1
    for name in correct:
        r = run_one(code_check, name)
        rows[name] = r
        if not clean(r):
            n_correct_flagged += 1
    line = "%d of %d faulty pass clean, %d of %d correct flagged" % (
        n_faulty_clean, len(faulty), n_correct_flagged, len(correct))
    return line, rows

def main(verbose=True):
    code_check = load_code_check()
    line, rows = counts(code_check, FAULTY, CORRECT)
    print(line)
    if verbose:
        for name, r in rows.items():
            print(" ", name, r.get("verdict"), r.get("tier") or "-",
                  "mismatches", r.get("mismatches"), "why", r.get("why", ""))
        if find_rscript():
            rline, rrows = counts(code_check, R_FAULTY, R_CORRECT)
            print("R copies (information):", rline)
            for name, r in rrows.items():
                print(" ", name, r.get("verdict"), r.get("tier") or "-",
                      "mismatches", r.get("mismatches"), "why", r.get("why", ""))
        else:
            print("R copies (information): skipped (no Rscript)")
    return line

if __name__ == "__main__":
    main()
