from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / "verify" / "external_bench"
if str(BENCH) not in sys.path:
    sys.path.insert(0, str(BENCH))

import rescience_catalog as C  # noqa: E402

BIB = """
@article{Demo:2023,
  title = {{[Re] Demo Paper}},
  journal = {ReScience C},
  year = {2023},
  volume = {9},
  number = {2},
  pages = {{#18}},
  doi = {10.5281/zenodo.8206607},
  url = {https://zenodo.org/record/8206607/files/article.pdf},
  code_url = {https://github.com/example/fact-guarantee},
  type = {Replication},
  language = {Python},
}

@article{Edit:2023,
  title = {{Editorial}},
  volume = {9},
  number = {2},
  pages = {{#46}},
  type = {Editorial},
  language = {Python},
  code_url = {},
}

@article{Rlang:2022,
  title = {{[Re] Bandits}},
  volume = {8},
  number = {2},
  pages = {{#23}},
  type = {Replication},
  language = {R},
  code_url = {https://github.com/example/repro},
  url = {https://zenodo.org/record/1/files/article.pdf},
}
"""


class RescienceCatalog(unittest.TestCase):
    def test_skips_editorials_and_assigns_ids(self):
        rows = C.parse_bib(BIB)
        ids = [r["id"] for r in rows]
        self.assertEqual(ids, ["rescience_c_08_02_23", "rescience_c_09_02_18"])
        py = next(r for r in rows if r["id"].endswith("_18"))
        self.assertEqual(py["code_url"], "https://github.com/example/fact-guarantee")
        self.assertTrue(C.language_is_r_or_python(py["language"]))
        r = next(x for x in rows if x["id"].endswith("_23"))
        self.assertTrue(C.language_is_r_or_python(r["language"]))

    def test_language_filter(self):
        self.assertTrue(C.language_is_r_or_python("Python"))
        self.assertTrue(C.language_is_r_or_python("python, bash"))
        self.assertTrue(C.language_is_r_or_python("R"))
        self.assertFalse(C.language_is_r_or_python("Julia"))
        self.assertFalse(C.language_is_r_or_python("MATLAB"))
        self.assertFalse(C.language_is_r_or_python(""))

    def test_spaced_article_format_and_github_blob_pdf(self):
        bib = """
@Article {Hudovernik:2026,
  title =        {{Learning with Noisy Labels [~Re]visited}},
  year =         {2026},
  volume =       {11},
  number =       {1},
  pages =        {{#2}},
  doi =          {10.5281/zenodo.18401497},
  url =          {https://zenodo.org/record/18401497/files/article.pdf},
  code_url =     {https://github.com/KlemenVovk/noisy-labels},
  type =         {Replication},
  language =     {Python},
}

@Article {Old:2019,
  title =        {{[Re] Insect natural enemies}},
  volume =       {5},
  number =       {1},
  pages =        {{#1}},
  type =         {Replication},
  language =     {Python},
  code_url =     {https://github.com/example/old},
  url =          {https://github.com/ReScience-Archives/demo/blob/master/article/demo.pdf},
}
"""
        rows = C.parse_bib(bib)
        self.assertEqual([r["id"] for r in rows], ["rescience_c_05_01_01", "rescience_c_11_01_02"])
        new = next(r for r in rows if r["id"].endswith("_02"))
        self.assertEqual(new["title"], "Learning with Noisy Labels [~Re]visited")
        self.assertTrue(new["article_pdf"].endswith("article.pdf"))
        old = next(r for r in rows if r["id"].endswith("_01"))
        self.assertTrue(old["article_pdf"].startswith("https://raw.githubusercontent.com/"))
        self.assertTrue(old["article_pdf"].endswith("article/demo.pdf"))


if __name__ == "__main__":
    unittest.main()
