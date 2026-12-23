#!/usr/bin/env python3
"""Deterministic tests for v7/paper_tokens.py. No model calls. Run: python3 -m unittest verify/formal/v7/test_paper_tokens.py"""
import os, shutil, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paper_tokens as PT

SHIPPED = "table & 1.234 & 5.678 \\\\\n"
STAMP = 0


class PaperTokens(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="pt_test_")
        os.makedirs(os.path.join(self.root, "output"))
        self.p = os.path.join(self.root, "output", "table.tex")
        open(self.p, "w").write(SHIPPED)
        os.utime(self.p, (STAMP, STAMP))
        self.before = {"output/table.tex": SHIPPED}
        self.t0 = time.time() - 1

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def rewrite(self, path, text):
        open(path, "w").write(text)
        now = time.time(); os.utime(path, (now, now))

    def test_exact_same_path_reproduction_is_kept(self):
        self.rewrite(self.p, SHIPPED)
        toks, used = PT.collect(self.root, self.before, self.t0)
        self.assertEqual(toks, ["1.234", "5.678"])
        self.assertEqual(used, ["output/table.tex"])

    def test_untouched_shipped_file_is_ignored(self):
        toks, used = PT.collect(self.root, self.before, self.t0)
        self.assertEqual(toks, []); self.assertEqual(used, [])

    def test_identical_copy_at_new_path_is_ignored(self):
        self.rewrite(os.path.join(self.root, "output", "table_copy.tex"), SHIPPED)
        toks, used = PT.collect(self.root, self.before, self.t0)
        self.assertEqual(toks, []); self.assertEqual(used, [])

    def test_changed_regenerated_file_is_kept(self):
        self.rewrite(self.p, "table & 1.999 & 5.678 \\\\\n")
        toks, used = PT.collect(self.root, self.before, self.t0)
        self.assertEqual(toks, ["1.999", "5.678"])
        self.assertEqual(used, ["output/table.tex"])

    def test_new_file_with_new_content_is_kept(self):
        self.rewrite(os.path.join(self.root, "output", "extra.txt"), "x 7.777\n")
        toks, used = PT.collect(self.root, self.before, self.t0)
        self.assertEqual(toks, ["7.777"])


if __name__ == "__main__":
    unittest.main()
