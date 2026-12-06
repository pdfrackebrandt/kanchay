"""Facade for the in-tree verify/ home: path, load, no sys.path mutation."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import rivendell_verify as rv  # noqa: E402


class TestVerifyHomeFacade(unittest.TestCase):
    def test_verify_dir_markers(self):
        d = rv.verify_dir()
        self.assertEqual(d, rv.product_root() / "verify")
        self.assertTrue((d / "run.sh").is_file())
        self.assertTrue((d / "code_check.py").is_file())

    def test_load_sandbox_and_no_sys_path_insert(self):
        before = list(sys.path)
        sandbox = rv.load("sandbox")
        self.assertEqual(before, sys.path)
        self.assertTrue(callable(sandbox.available))
        self.assertTrue(callable(sandbox.wrap))

    def test_load_rejects_bad_stem(self):
        for stem in ("../sandbox", "foo.bar", "foo/bar", r"foo\\bar", ""):
            with self.assertRaises(ValueError):
                rv.load(stem)


if __name__ == "__main__":
    unittest.main()
