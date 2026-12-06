"""Item 15: package hygiene lint (information only)."""
import os, sys, json, tempfile, shutil, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
os.environ.setdefault("VERIFY_R_PREFIX", "/work/repro/renv")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
import code_check
import hygiene

FIX = VERIFY / "fixtures" / "hygiene"


def run_pkg(name):
    code_check._refresh_toolchain()
    work = tempfile.mkdtemp()
    paper = os.path.join(work, "paper.txt")
    open(paper, "w").write("x")
    out = os.path.join(work, "code.json")
    try:
        code_check.run(str(FIX / name), paper, os.path.join(work, "stage"), out)
        return json.load(open(out))
    finally:
        shutil.rmtree(work, ignore_errors=True)


class Hygiene(unittest.TestCase):
    def test_absolute_path_and_no_lock_listed(self):
        issues = hygiene.lint(str(FIX / "abs_path_no_lock"))["issues"]
        kinds = [i.get("kind") for i in issues]
        blob = json.dumps(issues).lower()
        self.assertIn("absolute_path", kinds, issues)
        self.assertIn("no_lock_file", kinds, issues)
        self.assertTrue("c:/users/x" in blob or "absolute" in blob, issues)
        self.assertTrue("lock" in blob or "dependencies" in blob, issues)

    def test_hygiene_on_code_json_does_not_set_verdict(self):
        r = run_pkg("abs_path_no_lock")
        h = r.get("hygiene") or {}
        issues = h.get("issues") if isinstance(h, dict) else h
        blob = json.dumps(issues).lower()
        self.assertTrue(issues, r)
        self.assertTrue("absolute" in blob or "c:/users" in blob, issues)
        self.assertTrue("lock" in blob or "dependencies" in blob, issues)
        # hygiene is information only: the why/verdict must not be a hygiene string
        self.assertNotIn("hygiene", (r.get("why") or "").lower())


if __name__ == "__main__":
    unittest.main()
