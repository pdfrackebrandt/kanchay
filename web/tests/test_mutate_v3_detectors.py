"""Pin the y_shift first-difference skip and the corr-as-coefficient catch.

These run a handful of staged packages through the official code check.
They do not score the frozen v3 catalog.
"""
import os, sys, tempfile, unittest, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
import mutate_gen as G
import bench_mutate as M
import code_check


class DetectorFixes(unittest.TestCase):
    def _run_case(self, case):
        tmp = tempfile.mkdtemp(prefix="det_")
        pkg = Path(tmp) / "pkg"
        try:
            G.stage_case(case, pkg)
            return M.run_one(code_check, pkg)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _c(self, typ, base, seed, mutator, script, should_detect, expected=(), may_miss=False, wave="v3"):
        return G._case(
            "%s_%s_%s_s%d" % (typ, base, mutator, seed), typ, base, seed, mutator,
            script, should_detect, may_miss, list(expected), "test", wave=wave,
        )

    def test_fd_clean_y_shift_is_skipped_not_a_false_alarm(self):
        c = self._c("C", "fd", 1401, "fd_correct", "fd_correct", False)
        r = self._run_case(c)
        self.assertIsNone(r.get("error"), r)
        self.assertNotIn("y_shift", r.get("metamorphic_violations") or [], r)
        self.assertFalse(r.get("product_detected"), r)
        self.assertEqual(r.get("tier"), "reproduced+invariant", r)

    def test_growth_clean_y_shift_is_skipped_not_a_false_alarm(self):
        c = self._c("C", "fd", 1401, "fd_growth_correct", "fd_growth_correct", False)
        r = self._run_case(c)
        self.assertIsNone(r.get("error"), r)
        self.assertNotIn("y_shift", r.get("metamorphic_violations") or [], r)
        self.assertFalse(r.get("product_detected"), r)

    def test_rank_and_within_cleans_are_not_false_alarms(self):
        for base, script in (("ols", "ols_rank_yx"), ("ols", "ols_demean_both"),
                             ("fe", "fe_within_correct")):
            c = self._c("C", base, 1101 if base == "ols" else 1201, script, script, False)
            r = self._run_case(c)
            self.assertIsNone(r.get("error"), r)
            self.assertFalse(r.get("product_detected"), r)

    def test_corr_as_coef_known_truth_not_recovered(self):
        c = self._c("B", "ols", 1101, "corr_as_coef", "ols_corr_as_coef", True, ("known_truth",))
        r = self._run_case(c)
        self.assertIsNone(r.get("error"), r)
        self.assertEqual((r.get("known_truth") or {}).get("status"), "not-recovered", r)
        self.assertTrue(M.product_detected(r), r)

    def test_corr_as_coef_manual_known_truth_not_recovered(self):
        c = self._c("B", "ols", 1101, "corr_as_coef_manual", "ols_corr_as_coef_manual", True, ("known_truth",))
        r = self._run_case(c)
        self.assertIsNone(r.get("error"), r)
        self.assertEqual((r.get("known_truth") or {}).get("status"), "not-recovered", r)
        self.assertTrue(M.product_detected(r), r)

    def test_v2_catalog_hash_unchanged(self):
        frozen = G.load_frozen()
        self.assertEqual(
            frozen["sha256"],
            "3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e",
        )


if __name__ == "__main__":
    unittest.main()
