"""Item 11 part B: planted outcome shift."""
import os, sys, json, tempfile, shutil, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
FIX = VERIFY / "fixtures" / "known_truth"
NOT_RECOVERED = (
    "planted effect not recovered; expected for nonlinear models, otherwise needs a human look"
)


def run_pkg(name):
    import code_check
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


class KnownTruth(unittest.TestCase):
    def test_ols_recovered_with_delta_in_shifted(self):
        r = run_pkg("ols_correct_py")
        self.assertEqual(r["verdict"], "reproduced", r)
        kt = r.get("known_truth") or {}
        self.assertEqual(kt.get("status"), "recovered", kt)
        delta = kt.get("delta")
        self.assertTrue(delta, kt)
        hits = kt.get("shifted") or []
        self.assertTrue(hits, kt)
        self.assertTrue(
            any(h.get("before") and h.get("after") and delta is not None for h in hits),
            hits,
        )
        # after − before equals delta to one unit of the last printed digit
        from known_truth import _matches_delta
        self.assertTrue(
            any(_matches_delta(h["before"], h["after"], float(delta)) for h in hits),
            hits,
        )

    def test_hardcoded_not_recovered(self):
        r = run_pkg("hardcoded_py")
        self.assertEqual(r["verdict"], "reproduced", r)
        kt = r.get("known_truth") or {}
        self.assertEqual(kt.get("status"), "not-recovered", kt)
        self.assertEqual(kt.get("why"), NOT_RECOVERED)

    def test_log_y_not_applicable(self):
        r = run_pkg("log_y_py")
        self.assertEqual(r["verdict"], "reproduced", r)
        kt = r.get("known_truth") or {}
        self.assertEqual(kt.get("status"), "not-applicable", kt)


if __name__ == "__main__":
    unittest.main()
