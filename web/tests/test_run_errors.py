"""Item 14: run-error scan and sample-size reconciliation."""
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

FIX = VERIFY / "fixtures" / "run_errors"


def run_pkg(name, paper_text="x"):
    code_check._refresh_toolchain()
    work = tempfile.mkdtemp()
    paper = os.path.join(work, "paper.txt")
    open(paper, "w").write(paper_text)
    out = os.path.join(work, "code.json")
    try:
        code_check.run(str(FIX / name), paper, os.path.join(work, "stage"), out)
        return json.load(open(out))
    finally:
        shutil.rmtree(work, ignore_errors=True)


class RunErrors(unittest.TestCase):
    def test_error_in_first_lines_is_not_reproduced(self):
        r = run_pkg("error_in_r")
        self.assertNotEqual(r.get("verdict"), "reproduced", r)
        self.assertTrue(r.get("run_errors"), r)

    def test_n_gap_between_table_and_paper(self):
        r = run_pkg("n_gap_py", "Table 1 reports N = 520 observations.")
        self.assertTrue(r.get("n_gap"), r)
        g = r["n_gap"][0]
        self.assertEqual(g.get("paper"), 520, g)
        self.assertEqual(g.get("rerun"), 480, g)
        self.assertTrue(g.get("file"), g)


if __name__ == "__main__":
    unittest.main()
