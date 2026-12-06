"""Pin invariant-mode y_shift and the static first_diff_by_x catch.

These stage a handful of packages through the official code check.
They do not score the frozen v4 catalog.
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
import metamorphic as MM


class V4Detectors(unittest.TestCase):
    def _run_case(self, case):
        tmp = tempfile.mkdtemp(prefix="det4_")
        pkg = Path(tmp) / "pkg"
        try:
            G.stage_case(case, pkg)
            return M.run_one(code_check, pkg)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def _c(self, typ, base, seed, mutator, script, should_detect, expected=(), may_miss=False, wave="v4"):
        return G._case(
            "%s_%s_%s_s%d" % (typ, base, mutator, seed), typ, base, seed, mutator,
            script, should_detect, may_miss, list(expected), "test", wave=wave,
        )

    def test_demean_rank_within_not_false_alarms(self):
        for base, script, seed in (("ols", "ols_demean_both", 2101),
                                   ("ols", "ols_rank_yx", 2101),
                                   ("fe", "fe_within_correct", 2201)):
            c = self._c("C", base, seed, script, script, False)
            r = self._run_case(c)
            self.assertIsNone(r.get("error"), r)
            self.assertNotIn("y_shift", M.meta_violations(r), (script, r))
            self.assertFalse(M.product_detected(r), (script, r))
            self.assertEqual(r.get("tier"), "reproduced+invariant", (script, r))

    def test_fd_and_growth_still_skip_y_shift(self):
        for script in ("fd_correct", "fd_growth_correct"):
            c = self._c("C", "fd", 2401, script, script, False)
            r = self._run_case(c)
            self.assertIsNone(r.get("error"), r)
            self.assertNotIn("y_shift", M.meta_violations(r), (script, r))
            self.assertFalse(M.product_detected(r), (script, r))

    def test_wrong_index_diff_static_on_source(self):
        bad = '''
df = df.dropna(subset=["y", "x"]).sort_values("x")
d = df[["y", "x"]].diff().dropna()
# smf.ols("y ~ x")
'''
        good = '''
df = df.sort_values(["id", "t"])
d = df.groupby("id")[["y", "x"]].diff().dropna()
# smf.ols("y ~ x")
'''
        self.assertTrue(MM._wrong_index_diff_in(bad, "y", "x"))
        self.assertFalse(MM._wrong_index_diff_in(good, "y", "x"))

    def test_first_diff_by_x_is_caught(self):
        c = self._c("B", "ols", 2101, "first_diff_by_x", "ols_first_diff_by_x", True,
                    ("wrong_index_diff",))
        r = self._run_case(c)
        self.assertIsNone(r.get("error"), r)
        self.assertIn("wrong_index_diff", M.meta_violations(r), r)
        self.assertTrue(M.product_detected(r), r)
        self.assertEqual(r.get("tier"), "reproduced", r)

    def test_v2_and_v3_hashes_unchanged(self):
        self.assertEqual(
            G.load_frozen()["sha256"],
            "3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e",
        )
        self.assertEqual(
            G.load_frozen_v3()["sha256"],
            "a83cb87d947ea1015f1e5ca313be1f1393403fdcee8dccca189de1b06f67b688",
        )


if __name__ == "__main__":
    unittest.main()
