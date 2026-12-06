"""v1.2 entry-point detection. Does not score the official external set."""
import os, sys, tempfile, unittest, shutil, textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "verify"))
import entry


def _tree(files):
    tmp = tempfile.mkdtemp(prefix="entry_")
    for rel, body in files.items():
        p = Path(tmp) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(body)
    return tmp


class EntryV12(unittest.TestCase):
    def tearDown(self):
        pass

    def _plan(self, files):
        root = _tree(files)
        try:
            return entry.plan(root) + (root,)
        except Exception:
            shutil.rmtree(root, ignore_errors=True)
            raise

    def test_run_me(self):
        kind, cmds, meta, root = self._plan({"run_me.R": "cat('ok')\n"})
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R", (kind, meta))
        self.assertEqual(meta["rule"], "stem")

    def test_replication_code(self):
        kind, cmds, meta, root = self._plan({"replication_code.R": "1\n"})
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R")
        self.assertEqual(meta["rule"], "stem")

    def test_scripts_plus_readme_cwd(self):
        kind, cmds, meta, root = self._plan({
            "README.md": "Set the working directory to the parent folder, then run Rscript scripts/run_hbg_replication.R\n",
            "scripts/run_hbg_replication.R": "1\n",
            "data/x.csv": "a,b\n1,2\n",
        })
        try:
            self.assertEqual(kind, "R", meta)
            self.assertEqual(os.path.realpath(meta["cwd"]), os.path.realpath(root))
        finally:
            shutil.rmtree(root, ignore_errors=True)

    def test_numbered_scripts(self):
        kind, cmds, meta, root = self._plan({
            "01_clean.R": "1\n",
            "02_estimate.R": "2\n",
            "03_tables.R": "3\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R")
        self.assertEqual(meta["rule"], "numbered")
        self.assertEqual(len(cmds), 3)

    def test_single_analysis(self):
        kind, cmds, meta, root = self._plan({
            "ChangingHearts_GublerEtAl_Jul2021.R": "1\n",
            "helper_functions.R": "f <- 1\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R", meta)
        self.assertIn(meta["rule"], {"single", "mainish"})

    def test_stata_only(self):
        kind, cmds, meta, root = self._plan({"Analysis.do": "use foo.dta\nreg y x\n"})
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "not-runnable")
        self.assertTrue(meta.get("stata_only"))
        self.assertIn("Stata-only", cmds)

    def test_ancillary_r_does_not_make_stata_runnable(self):
        kind, cmds, meta, root = self._plan({
            "README.txt": "Main analysis is Analysis.do. Power.R is a power calculation only.\n",
            "Analysis.do": "reg y x\n",
            "Power.R": "power.t.test(n=10)\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "not-runnable")
        self.assertIn("Stata", cmds)

    def test_r_replication_alongside_do_is_runnable(self):
        kind, cmds, meta, root = self._plan({
            "README.md": "Run replication_code.R to reproduce all tables. Stata files are provided as well.\n",
            "replication_code.R": "1\n",
            "estimate.do": "reg y x\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R", (kind, cmds, meta))

    def test_stata_do_saved_as_txt(self):
        kind, cmds, meta, root = self._plan({
            "README.md": "The file analysis.txt is a Stata do-file.\n",
            "analysis.txt": "clear all\nuse data.dta\nreg y x\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "not-runnable")
        self.assertTrue(meta.get("stata_only") or "Stata" in cmds)

    def test_readme_declared_order(self):
        kind, cmds, meta, root = self._plan({
            "README.md": "First run helper_setup.R then table_1.R and table_2.R.\nWait, helper is a library. Run table_1.R then table_2.R.\n",
            "table_1.R": "1\n",
            "table_2.R": "2\n",
            "helper_setup.R": "f <- 1\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R")
        # helper_setup may or may not be excluded; tables must be present
        self.assertTrue(len(cmds) >= 2, meta)

    def test_classic_main_still_wins(self):
        kind, cmds, meta, root = self._plan({
            "main.R": "1\n",
            "run_me.R": "2\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R")
        self.assertEqual(meta["rule"], "classic_R")

    def test_an_main(self):
        kind, cmds, meta, root = self._plan({
            "an_main.R": "1\n",
            "an_fig.R": "2\n",
        })
        shutil.rmtree(root, ignore_errors=True)
        self.assertEqual(kind, "R", meta)
        self.assertEqual(meta["rule"], "mainish")
