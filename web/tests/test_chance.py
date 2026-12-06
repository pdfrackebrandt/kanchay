"""Item 12: chance baseline for the paper cross-check."""
import os, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "verify"))
import code_check

# Three decimal values, each with at least three significant digits.
TABLE = ["0.471", "0.128", "0.893"]
CONTAINING = "Table 1 reports estimates of 0.471, 0.128 and 0.893."
UNRELATED = "Unrelated figures: 1.882, 0.044, 3.617, 2.205, 0.759, 4.330, 1.046, 5.118."


class ChanceBaseline(unittest.TestCase):
    def test_unrelated_paper_p_above_005(self):
        pm = code_check.paper_match(TABLE, UNRELATED, seed="unrelated")
        self.assertEqual(pm["of"], 3, pm)
        self.assertGreater(pm["p_value"], 0.05, pm)

    def test_containing_paper_p_below_0001(self):
        pm = code_check.paper_match(TABLE, CONTAINING, seed="containing")
        self.assertEqual(pm["found"], 3, pm)
        self.assertEqual(pm["of"], 3, pm)
        self.assertLess(pm["p_value"], 0.001, pm)

    def test_short_tokens_are_ignored(self):
        # 0.1 and 0.05 have fewer than 3 significant digits
        pm = code_check.paper_match(["0.1", "0.05", "0.471"], "mentions 0.1 and 0.05 only", seed="short")
        self.assertEqual(pm["of"], 1, pm)
        self.assertEqual(pm["found"], 0, pm)

    def test_binoms_and_decoys_are_deterministic(self):
        self.assertEqual(code_check.binom_tail(0, 10, 0.3), 1.0)
        self.assertEqual(code_check.binom_tail(11, 10, 0.5), 0.0)
        a = code_check.paper_match(TABLE, CONTAINING, seed="det")
        b = code_check.paper_match(TABLE, CONTAINING, seed="det")
        self.assertEqual(a, b)


if __name__ == "__main__":
    unittest.main()
