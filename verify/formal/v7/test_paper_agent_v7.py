#!/usr/bin/env python3
"""Deterministic tests for v7/paper_agent_v7.py. No model calls, no agent run.
Run: python3 -m unittest discover -s verify/formal/v7 -p 'test_*.py'"""
import json, os, shutil, sys, tempfile, time, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paper_agent_v7 as W

PA = W.PA
TABLE = "table & 1.234 & 5.678 \\\\\n"
LOG = "iteration 3: ll = -9.876\n"
DATA = "x,y\n0.5,4.321\n"  # snapshot skips paths under /data/


class Wrapper(unittest.TestCase):
    def setUp(self):
        self.work = tempfile.mkdtemp(prefix="pav7_test_")
        self.pkg = os.path.join(self.work, "pkg"); os.makedirs(os.path.join(self.pkg, "output"))
        os.makedirs(os.path.join(self.pkg, "data"))
        self.write(os.path.join(self.pkg, "output", "table.tex"), TABLE)
        self.write(os.path.join(self.pkg, "output", "run.log"), LOG)
        self.write(os.path.join(self.pkg, "data", "series.csv"), DATA)
        # same flow as paper_agent.do(): unpack, snapshot, stamp every file with mtime 0
        W.install()
        self.root = PA.unpack(self.pkg, os.path.join(self.work, "w"))
        self.before = PA.code_check.snapshot(self.root)
        for r_, ds, fs in os.walk(self.root):
            for f in fs:
                os.utime(os.path.join(r_, f), (0, 0))
        self.t0 = time.time() - 1

    def tearDown(self):
        PA.unpack = W._V6_UNPACK
        PA.check = W._V6_CHECK
        shutil.rmtree(self.work, ignore_errors=True)

    @staticmethod
    def write(path, text):
        with open(path, "w") as f: f.write(text)

    def rewrite(self, rel, text):
        """Rewrite in place with a fresh mtime, as a program regenerating the file would."""
        p = os.path.join(self.root, rel)
        self.write(p, text)
        n = time.time(); os.utime(p, (n, n))

    def tokens(self):
        return PA.check(self.root, self.before, self.t0, None, None)

    def test_snapshot_omits_some_collector_files(self):
        self.assertIn("output/table.tex", self.before)
        self.assertNotIn("output/run.log", self.before)
        self.assertNotIn("data/series.csv", self.before)

    def test_installed_check_is_v7(self):
        self.assertIs(PA.check, W.check_v7)

    def test_exact_same_path_reproduction_is_kept(self):
        self.rewrite("output/table.tex", TABLE)
        self.rewrite("output/run.log", LOG)       # omitted by snapshot
        self.rewrite("data/series.csv", DATA)     # omitted by snapshot (SKIP path)
        c = self.tokens()
        self.assertEqual(c["regen_tokens"], ["-9.876", "0.5", "1.234", "4.321", "5.678"])
        self.assertEqual(c["token_collector"], "v7")

    def test_untouched_shipped_files_are_ignored(self):
        c = self.tokens()
        self.assertEqual(c["regen_tokens"], [])

    def test_identical_copies_at_new_paths_are_ignored(self):
        self.rewrite("output/table_copy.tex", TABLE)
        self.rewrite("output/run_copy.log", LOG)
        self.rewrite("elsewhere.csv", DATA)
        c = self.tokens()
        self.assertEqual(c["regen_tokens"], [])

    def test_changed_regeneration_and_new_output_are_kept(self):
        self.rewrite("output/table.tex", "table & 1.999 & 5.678 \\\\\n")
        self.rewrite("output/extra.txt", "z 7.777\n")
        c = self.tokens()
        self.assertEqual(c["regen_tokens"], ["1.999", "5.678", "7.777"])

    def test_shipped_comparison_unchanged_from_v6(self):
        self.rewrite("output/table.tex", TABLE)
        c7 = self.tokens()
        c6 = W._V6_CHECK(self.root, self.before, self.t0, None, None)
        for k in c6:
            if k != "regen_tokens": self.assertEqual(c7[k], c6[k], k)
        self.assertEqual(c6["regen_tokens"], [])  # the v6 bug: exact reproduction dropped


class DevSimulation(unittest.TestCase):
    """Development paper 21419250 only: exact reproduction simulated through the wrapper's do(), agent stubbed (no model call)."""
    PKG = "/workspace/lean_eval/code/data/21419250/pkg"
    TARGETS = os.path.join(os.path.dirname(HERE), "v5_3", "TARGETS_DEV_V5_3.json")

    def run_do(self, entry_install, rewrite):
        out = tempfile.mkdtemp(prefix="pav7_dev_")
        man = os.path.join(out, "manifest.json")
        json.dump({"data_dir": os.path.dirname(os.path.dirname(self.PKG))}, open(man, "w"))
        tg = json.load(open(self.TARGETS))
        old_agent, old_work = PA.ac.agent, PA.rc.WORK
        def fake_agent(task, root, steps, t0, system=None, first=None):
            open(steps, "w").close()
            rewrite(root)
            return {"steps": 0, "commands": 0, "summary": "stub: no model call"}
        PA.ac.agent = fake_agent
        PA.rc.WORK = os.path.join(out, "work")
        try:
            if entry_install: W.install()
            else: PA.unpack = W._V6_UNPACK; PA.check = W._V6_CHECK
            res = (W.do if entry_install else PA.do)(man, tg, out, "21419250")
        finally:
            PA.ac.agent, PA.rc.WORK = old_agent, old_work
            PA.unpack = W._V6_UNPACK; PA.check = W._V6_CHECK
        saved = json.load(open(os.path.join(out, "21419250", "result.json")))
        shutil.rmtree(out, ignore_errors=True)
        return res, saved

    @staticmethod
    def rewrite_all(root):
        for r_, ds, fs in os.walk(root):
            ds[:] = [d for d in ds if d not in W.PT.SKIP_DIRS]
            for f in fs:
                p = os.path.join(r_, f)
                if f.lower().endswith(W.PT.TEXT_EXT) and os.path.getsize(p) < W.PT.MAX_SIZE:
                    b = open(p, "rb").read(); open(p, "wb").write(b)
                    n = time.time(); os.utime(p, (n, n))

    @staticmethod
    def rewrite_snapshot_only(root):
        for rel in PA.code_check.snapshot(root):
            p = os.path.join(root, rel)
            b = open(p, "rb").read(); open(p, "wb").write(b)
            n = time.time(); os.utime(p, (n, n))

    def setUp(self):
        if not os.path.isdir(self.PKG): self.skipTest("development package not on this machine")

    def test_exact_reproduction_all_readable_files(self):
        r6, _ = self.run_do(False, self.rewrite_all)
        r7, s7 = self.run_do(True, self.rewrite_all)
        self.assertEqual(r6["paper_target"]["found"], 3)
        self.assertEqual(r7["paper_target"]["found"], 126)
        self.assertEqual(s7["token_collector"], "v7")
        self.assertEqual((r7["matched"], r7["numbers_compared_to_shipped"]), (492, 492))

    def test_exact_reproduction_snapshot_files_only(self):
        r6, _ = self.run_do(False, self.rewrite_snapshot_only)
        r7, _ = self.run_do(True, self.rewrite_snapshot_only)
        self.assertEqual(r6["paper_target"]["found"], 0)
        self.assertEqual(r7["paper_target"]["found"], 126)

    def test_nothing_regenerated_scores_zero(self):
        r7, _ = self.run_do(True, lambda root: None)
        self.assertEqual(r7["paper_target"]["found"], 0)


if __name__ == "__main__":
    unittest.main()
