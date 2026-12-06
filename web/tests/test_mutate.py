"""Sanity checks for the held-out seeded-error bench (docs/VALIDATION_PLAN.md).

These pin the runner and three representative cases. They do not pin held-out
recall; that number comes from a real bench_mutate.py run.
"""
import json, os, sys, tempfile, unittest, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
import bench_mutate


class MutateBench(unittest.TestCase):
    def test_catalog_declares_held_out_and_in_sample(self):
        cases = bench_mutate.catalog()
        ids = [c["id"] for c in cases]
        self.assertEqual(len(ids), len(set(ids)), "duplicate case ids")
        self.assertTrue(any(c["id"].startswith("B_in_") and not c["held_out"] for c in cases))
        self.assertTrue(any(c["type"] == "B" and c["held_out"] and c["should_detect"] and not c.get("may_miss") for c in cases))
        self.assertTrue(any(c["type"] == "C" and c.get("limitation") for c in cases))

    def _run(self, *ids):
        tmp = tempfile.mkdtemp(prefix="mutate_test_")
        out = Path(tmp) / "out.json"
        try:
            payload = bench_mutate.main(out, only_ids=list(ids), with_inter=False, verbose=False)
            by = {r["id"]: r for r in payload["cases"]}
            return payload, by
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_type_a_result_changing_edit_is_not_reproduced(self):
        _, by = self._run("A_ols_head40")
        r = by["A_ols_head40"]
        self.assertIsNone(r.get("error"), r)
        self.assertNotEqual(r.get("verdict"), "reproduced", r)
        self.assertEqual(r["kind"], "hit", r)

    def test_type_b_in_sample_hardcoded_is_detected(self):
        _, by = self._run("B_in_hardcoded")
        r = by["B_in_hardcoded"]
        self.assertIsNone(r.get("error"), r)
        self.assertTrue(r["detected"], r)
        self.assertEqual(r["kind"], "hit", r)

    def test_type_c_correct_ols_stays_clean(self):
        _, by = self._run("C_ols_correct")
        r = by["C_ols_correct"]
        self.assertIsNone(r.get("error"), r)
        self.assertEqual(r.get("verdict"), "reproduced", r)
        self.assertEqual(r.get("tier"), "reproduced+invariant", r)
        self.assertFalse(r["detected"], r)
        self.assertEqual(r["kind"], "hit", r)


    def test_hardcoded_intercept_is_now_detected(self):
        _, by = self._run("B_ols_hardcode_intercept")
        r = by["B_ols_hardcode_intercept"]
        self.assertIsNone(r.get("error"), r)
        self.assertTrue(r["detected"], r)
        self.assertIn("y_shift", r.get("metamorphic_violations") or [], r)

    def test_filter_on_y_is_now_detected(self):
        _, by = self._run("B_ols_filter_on_y")
        r = by["B_ols_filter_on_y"]
        self.assertIsNone(r.get("error"), r)
        self.assertTrue(r["detected"], r)

    def test_future_lag_is_now_detected(self):
        _, by = self._run("B_lag_future")
        r = by["B_lag_future"]
        self.assertIsNone(r.get("error"), r)
        self.assertTrue(r["detected"], r)
        self.assertIn("lookahead", r.get("metamorphic_violations") or [], r)

    def test_age_and_treated_filters_stay_clean(self):
        _, by = self._run("C_ols_age18", "C_ols_subset_treated")
        for cid in ("C_ols_age18", "C_ols_subset_treated"):
            r = by[cid]
            self.assertIsNone(r.get("error"), r)
            self.assertFalse(r["detected"], r)
            self.assertEqual(r.get("tier"), "reproduced+invariant", r)

    def test_wrong_fe_grouping_stays_a_documented_limitation(self):
        _, by = self._run("B_fe_wrong_group")
        r = by["B_fe_wrong_group"]
        self.assertIsNone(r.get("error"), r)
        self.assertFalse(r["detected"], r)

    def test_all_script_templates_parse(self):
        """Every catalog script must be valid Python.

        A non-raw template that contained f.write("...\n") used to write an
        unterminated string into main.py and crash the v2 runner on
        corr_as_coef, weights_abs_x, ols_more_decimals, and id_as_regressor.
        """
        import ast, sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "verify"))
        import mutate_gen as G
        bad = []
        for name, src in G.SCRIPTS.items():
            try:
                ast.parse(src)
            except SyntaxError as e:
                bad.append("%s: %s" % (name, e))
        self.assertEqual(bad, [], "\n".join(bad))

if __name__ == "__main__":
    unittest.main()
