import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "verify"))
import stata_translate as S


class Criterion(unittest.TestCase):
    def test_shipped_match_is_reproduced(self):
        self.assertTrue(S.reproduced({"verdict": "reproduced", "numbers_compared": 4, "mismatches": 0, "runs": [{"rc": 0}]}))

    def test_mismatch_is_not(self):
        self.assertFalse(S.reproduced({"verdict": "partial", "numbers_compared": 4, "mismatches": 1, "runs": [{"rc": 0}]}))

    def test_paper_match_all_found(self):
        code = {"verdict": "partial", "why": "no shipped outputs to compare against",
                "numbers_compared": 0, "mismatches": 0, "runs": [{"rc": 0}],
                "files": [{"paper_match": {"found": 3, "of": 3}}]}
        self.assertTrue(S.reproduced(code))

    def test_paper_match_miss_is_not(self):
        code = {"verdict": "partial", "numbers_compared": 0, "mismatches": 0, "runs": [{"rc": 0}],
                "files": [{"paper_match": {"found": 1, "of": 3}}]}
        self.assertFalse(S.reproduced(code))

    def test_not_runnable_is_not(self):
        self.assertFalse(S.reproduced({"verdict": "not-runnable", "why": "Stata-only"}))

    def test_extract_fenced_python(self):
        body, lang = S._extract_script("here\n```python\nimport pandas as pd\nprint(1)\n```\n")
        self.assertEqual(lang, "python")
        self.assertTrue(S.parses(body, lang))

    def test_nonzero_rc_is_not(self):
        self.assertFalse(S.reproduced({"verdict": "reproduced", "numbers_compared": 4, "mismatches": 0, "runs": [{"rc": 1}]}))

    def test_paper_match_of_zero_is_not(self):
        code = {"verdict": "partial", "numbers_compared": 0, "mismatches": 0, "runs": [{"rc": 0}],
                "files": [{"paper_match": {"found": 0, "of": 0}}]}
        self.assertFalse(S.reproduced(code))

    def test_no_paper_match_is_not(self):
        self.assertFalse(S.reproduced({"verdict": "partial", "numbers_compared": 0, "mismatches": 0, "runs": [{"rc": 0}], "files": []}))

    def test_extract_fenced_r(self):
        body, lang = S._extract_script("```r\nlibrary(haven)\nprint(1)\n```\n")
        self.assertEqual(lang, "R")
        self.assertTrue(S.parses(body, lang))

    def test_empty_source_is_skipped(self, tmp_path=None):
        import tempfile, os
        d = tempfile.mkdtemp()
        try:
            info = S.translate_into(d, d)
            self.assertEqual(info["status"], "skipped")
            self.assertEqual(info["why"], "no do-file source")
        finally:
            os.rmdir(d)

    def test_prompt_is_blinded(self):
        # Paths and emails must not appear raw in the translator prompt.
        src = "use /home/user/project/data.dta\nreg y x"
        text = S._prompt(src, ["data.dta"])
        self.assertNotIn("/home/user/project/data.dta", text)
        self.assertIn("<path>", text)
        self.assertNotRegex(text, r"https?://")
