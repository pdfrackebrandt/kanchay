"""Item 10: invariant checks and a tier above reproduced."""
import os, sys, json, tempfile, shutil, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
sys.path.insert(0, str(ROOT / "web"))
import code_check
import ui

FIX = VERIFY / "fixtures" / "known_truth"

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

def test_named(r, name):
    return next((t for t in (r.get("metamorphic") or {}).get("tests") or [] if t.get("name") == name), {})

class Metamorphic(unittest.TestCase):
    def test_correct_ols_and_fe_get_top_tier(self):
        for name in ("ols_correct_py", "fe_correct_py"):
            with self.subTest(name=name):
                r = run_pkg(name)
                self.assertEqual(r["verdict"], "reproduced", r)
                self.assertEqual(r.get("tier"), "reproduced+invariant", r.get("metamorphic"))
                self.assertEqual((r.get("metamorphic") or {}).get("status"), "passed")

    def test_unsorted_lag_row_shuffle_violation(self):
        r = run_pkg("lag_unsorted_py")
        self.assertEqual(r["verdict"], "reproduced")
        self.assertNotEqual(r.get("tier"), "reproduced+invariant")
        t = test_named(r, "row_shuffle")
        self.assertTrue(t.get("violations"), t)

    def test_threshold_unit_rescale_violation(self):
        r = run_pkg("threshold_py")
        t = test_named(r, "unit_rescale")
        self.assertTrue(t.get("violations"), t)
        self.assertIn("needs a human look", t.get("why") or "")
        self.assertNotEqual(r.get("tier"), "reproduced+invariant")

    def test_hardcoded_and_ignore_fail_jitter(self):
        for name in ("hardcoded_py", "ignore_data_py"):
            with self.subTest(name=name):
                r = run_pkg(name)
                t = test_named(r, "jitter")
                self.assertTrue(t.get("violations"), t)
                self.assertNotEqual(r.get("tier"), "reproduced+invariant")

    def test_rds_only_not_applicable(self):
        r = run_pkg("rds_only_py")
        self.assertEqual(r["verdict"], "reproduced")
        self.assertEqual((r.get("metamorphic") or {}).get("status"), "not-applicable")
        self.assertEqual(r.get("tier"), "reproduced")

    def test_ui_and_report_list_looks_not_errors(self):
        r = run_pkg("threshold_py")
        html = ui.details_code(r)
        self.assertIn("needs a human look", html)
        self.assertNotIn("error finding", html.lower().replace("not an error finding", ""))
        # summarize must not paint a reproduced package as a code error
        summ = ui.summarize(None, r, None)
        self.assertEqual(summ[0][3], "ok", summ[0])

if __name__ == "__main__":
    unittest.main()
