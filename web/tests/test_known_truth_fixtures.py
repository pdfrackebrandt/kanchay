"""Item 11 part A: known-outcome fixtures reproduce, and the planted bench is 4 of 4 / 0 of 2."""
import os, sys, tempfile, json, unittest, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "verify"
os.environ.setdefault("VERIFY_PYTHON", "/work/repro/pyenv/bin/python")
if not os.path.isfile(os.environ["VERIFY_PYTHON"]):
    os.environ["VERIFY_PYTHON"] = sys.executable
sys.path.insert(0, str(VERIFY))
import bench_planted
import code_check

FIX = VERIFY / "fixtures" / "known_truth"
OFFICIAL = bench_planted.FAULTY + bench_planted.CORRECT

class KnownTruthFixtures(unittest.TestCase):
    def test_official_packages_reproduce(self):
        code_check.PY = os.environ["VERIFY_PYTHON"]
        for name in OFFICIAL:
            with self.subTest(name=name):
                work = tempfile.mkdtemp()
                try:
                    paper = os.path.join(work, "paper.txt")
                    open(paper, "w").write("x")
                    out = os.path.join(work, "code.json")
                    code_check.run(str(FIX / name), paper, os.path.join(work, "stage"), out)
                    r = json.load(open(out))
                    self.assertEqual(r["verdict"], "reproduced", (name, r.get("why"), r.get("runs")))
                    self.assertEqual(r["mismatches"], 0, r)
                finally:
                    shutil.rmtree(work, ignore_errors=True)

    def test_recorded_before_line_is_kept(self):
        recorded = (FIX / "BENCH_BEFORE.txt").read_text().splitlines()[0].strip()
        self.assertEqual(recorded, "4 of 4 faulty pass clean, 0 of 2 correct flagged")

    def test_bench_after_metamorphic_line(self):
        line = bench_planted.main(verbose=False)
        self.assertEqual(line, "0 of 4 faulty pass clean, 0 of 2 correct flagged")
        recorded = (FIX / "BENCH_AFTER.txt").read_text().splitlines()[0].strip()
        self.assertEqual(recorded, line)

if __name__ == "__main__":
    unittest.main()
