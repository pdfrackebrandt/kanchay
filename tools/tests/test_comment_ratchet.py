import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import comment_ratchet as R


def counted(source, kind="py"):
    found = R.python_comments(source) if kind == "py" else R.shell_comments(source)
    return R.count_comments(found)


class CountTest(unittest.TestCase):
    def test_python_exemptions(self):
        src = (
            "#!/usr/bin/env python3\n"
            "# -*- coding: utf-8 -*-\n"
            "import os  # noqa: F401\n"
            "x = 1  # type: int\n"
            "# ADR: docs/adr/0001-example.md\n"
            '"""Docstrings are not comments. # nor is this"""\n'
            "s = '# not a comment'\n"
            "y = 2  # a real comment\n"
        )
        self.assertEqual(counted(src), 1)

    def test_licence_header_is_exempt(self):
        src = "# Copyright 2026 Example\n# Licensed under MIT\n# counted\nx = 1\n# counted\n"
        self.assertEqual(counted(src), 2)

    def test_shell_comments(self):
        src = (
            "#!/bin/bash\n"
            "# counted\n"
            "echo \"# not\" '# not' $# ${#arr[@]}  # counted\n"
            "cat <<EOF\n# inside heredoc\nEOF\n"
            "# shellcheck disable=SC2086\n"
        )
        self.assertEqual(counted(src, "sh"), 2)


class RatchetTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        (self.root / "tools").mkdir()
        self.write("a.py", "x = 1  # one\n# two\n")
        self.write("b.sh", "echo hi\n")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        (self.root / rel).write_text(text)
        subprocess.run(["git", "add", rel], cwd=self.root, check=True)

    def run_tool(self, *args):
        return R.main(["--root", str(self.root), *args])

    def baseline(self):
        return json.loads((self.root / "tools" / "comment_baseline.json").read_text())

    def test_init_then_pass(self):
        self.assertEqual(self.run_tool("--init"), 0)
        self.assertEqual(self.baseline(), {"a.py": 2})
        self.assertEqual(self.run_tool(), 0)
        self.assertEqual(self.run_tool("--init"), 2)

    def test_new_comment_fails(self):
        self.run_tool("--init")
        self.write("a.py", "x = 1  # one\n# two\n# three\n")
        self.assertEqual(self.run_tool(), 1)

    def test_new_file_with_comment_fails(self):
        self.run_tool("--init")
        self.write("c.py", "# new\n")
        self.assertEqual(self.run_tool(), 1)

    def test_adr_pointer_is_allowed(self):
        self.run_tool("--init")
        self.write("c.py", "# ADR: docs/adr/0001-x.md\nx = 1\n")
        self.assertEqual(self.run_tool(), 1)
        (self.root / "docs" / "adr").mkdir(parents=True)
        (self.root / "docs" / "adr" / "0001-x.md").write_text("# x\n")
        self.assertEqual(self.run_tool(), 1)
        self.write("docs/adr/0001-x.md", "# x\n")
        self.assertEqual(self.run_tool(), 0)
        self.write("d.py", "x = 1  # see docs/adr/0001-x.md for the reason\n")
        self.assertEqual(self.run_tool(), 1)

    def test_update_only_lowers(self):
        self.run_tool("--init")
        self.write("a.py", "x = 1\n")
        self.assertEqual(self.run_tool("--update"), 0)
        self.assertEqual(self.baseline(), {})
        self.write("a.py", "x = 1  # back\n")
        self.assertEqual(self.run_tool("--update"), 1)
        self.assertEqual(self.baseline(), {})


if __name__ == "__main__":
    unittest.main()
