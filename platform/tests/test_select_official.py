"""Official-set selection rule (docs/EXTERNAL_V3.md §E)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "verify" / "external_bench"
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))

import select_official as S  # noqa: E402


def _cands(*pairs):
    # pairs: (id, verdict)
    return [{"id": i, "verdict": v} for i, v in pairs]


class SelectOfficial(unittest.TestCase):
    def test_lexicographic_order(self):
        rows = S.select_official(_cands(("b", "error_present"), ("a", "clean_reproduced")))
        self.assertEqual([r["id"] for r in rows], ["a", "b"])

    def test_balance_cap_skips_leading_arm(self):
        # 11 clean then 1 error: the 11th clean is 10 ahead of 0, but later
        # error remains, so the 11th clean is skipped; error is taken; then
        # remaining cleans may resume.
        pairs = [("c%02d" % i, "clean_reproduced") for i in range(12)]
        pairs.append(("e00", "error_present"))
        rows = S.select_official(_cands(*pairs))
        ids = [r["id"] for r in rows]
        # After 10 cleans (c00-c09), taking c10 would make the clean arm 11
        # vs 0, more than 10 ahead, with e00 still later, so c10 and c11
        # are skipped and e00 is taken.
        self.assertNotIn("c10", ids)
        self.assertNotIn("c11", ids)
        self.assertIn("e00", ids)
        self.assertEqual(S.arm_counts(rows), (1, 10))

    def test_exhausted_trailing_arm_is_taken(self):
        # 12 cleans and no errors: trailing arm is exhausted, so all cleans
        # are taken (the cap does not drop them).
        pairs = [("c%02d" % i, "clean_reproduced") for i in range(12)]
        rows = S.select_official(_cands(*pairs))
        self.assertEqual(len(rows), 12)
        self.assertEqual(S.arm_counts(rows), (0, 12))

    def test_max_official_stops_at_80(self):
        pairs = []
        for i in range(50):
            pairs.append(("p%02d_c" % i, "clean_reproduced"))
            pairs.append(("p%02d_e" % i, "error_present"))
        rows = S.select_official(_cands(*pairs), max_official=80)
        self.assertEqual(len(rows), 80)
        err, clean = S.arm_counts(rows)
        self.assertLessEqual(abs(err - clean), 10)
        self.assertEqual(err + clean, 80)

    def test_empty(self):
        self.assertEqual(S.select_official([]), [])


if __name__ == "__main__":
    unittest.main()
