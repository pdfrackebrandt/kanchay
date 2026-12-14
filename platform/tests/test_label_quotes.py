"""Verbatim quote classification for official labels."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "verify" / "external_bench"
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))

import label_quotes as Q  # noqa: E402


class LabelQuotes(unittest.TestCase):
    def test_clean_quote_is_verbatim(self):
        text = (
            "The package is complete. We do not find any coding errors that "
            "undermine the authors' analysis or conclusions. See the tables."
        )
        got = Q.classify_quotes(text, kind="i4r")
        self.assertEqual(got["verdict"], "clean_reproduced")
        self.assertIn(got["quote"], Q.dehyph(text))
        self.assertIn("We do not find any coding errors", got["quote"])

    def test_error_quote_is_verbatim(self):
        text = (
            "After running the scripts we identified a coding error in the "
            "authors' analysis code. The estimate changes sign."
        )
        got = Q.classify_quotes(text, kind="i4r")
        self.assertEqual(got["verdict"], "error_present")
        self.assertIn(got["quote"], Q.dehyph(text))

    def test_ambiguous_both_patterns(self):
        text = (
            "We do not find any coding errors in the main results. "
            "Separately, we identified a coding error in the appendix script."
        )
        got = Q.classify_quotes(text, kind="i4r")
        self.assertIsNone(got["verdict"])
        self.assertEqual(got["reason"], "ambiguous")

    def test_no_quote(self):
        got = Q.classify_quotes("This is a methods paper about standard errors.", kind="i4r")
        self.assertIsNone(got["verdict"])
        self.assertEqual(got["reason"], "no_quote")

    def test_generic_literature_unlabeled(self):
        text = "We identified a coding error in the literature on this topic, not in this package."
        got = Q.classify_quotes(text, kind="i4r")
        self.assertIsNone(got["verdict"])
        self.assertEqual(got["reason"], "generic_literature")

    def test_rescience_clean(self):
        text = "After reimplementing the model, we obtained the same results as the original paper."
        got = Q.classify_quotes(text, kind="rescience")
        self.assertEqual(got["verdict"], "clean_reproduced")
        self.assertIn(got["quote"], Q.dehyph(text))

    def test_rescience_unreplicated_original_is_not_error(self):
        text = (
            "We were unable to reproduce the original results, suggesting a "
            "problem in the original paper rather than in our code."
        )
        got = Q.classify_quotes(text, kind="rescience")
        self.assertIsNone(got["verdict"])
        # either no_quote (no error-in-package pattern) or unreplicated_original
        self.assertIn(got["reason"], {"no_quote", "unreplicated_original"})

    def test_rescience_error_in_downloaded_code(self):
        text = "We found a coding error in the published replication code that flips a sign."
        got = Q.classify_quotes(text, kind="rescience")
        self.assertEqual(got["verdict"], "error_present")
        self.assertIn(got["quote"], Q.dehyph(text))

    def test_never_invents_quote(self):
        text = "We successfully reproduced the main results of the study."
        got = Q.classify_quotes(text, kind="i4r")
        self.assertEqual(got["verdict"], "clean_reproduced")
        self.assertIn(got["quote"], Q.dehyph(text))
        self.assertNotIn("invented", got["quote"].lower())


if __name__ == "__main__":
    unittest.main()
