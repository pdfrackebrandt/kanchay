import json, os, sys, tempfile, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "verify"))
from numdiff import compare
import code_check as cc

def nb(cells):
    return {"cells": [{"cell_type": "code", "source": s, "outputs": o} for s, o in cells], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}
txt = lambda t, name="stdout": {"output_type": "stream", "name": name, "text": t}
err = lambda e, v: {"output_type": "error", "ename": e, "evalue": v, "traceback": []}

class Compare(unittest.TestCase):
    def test_printed_precision(self):
        self.assertEqual(compare("1.66667 2.5", "1.66666663 2.5000001")["n_mismatch"], 0)
        self.assertEqual(compare("0.45 15", "0.46 7")["n_mismatch"], 2)  # real differences still caught

    def test_extra_leading_token_is_one_mismatch(self):
        self.assertEqual(compare("1 2 3", "9 1 2 3")["n_mismatch"], 1)

    def test_cells(self):
        d = tempfile.mkdtemp(); a, b = f"{d}/a.ipynb", f"{d}/b.ipynb"
        json.dump(nb([("print(x)", [txt("1.5 2.5")]), ("plot()", [txt("3.25")]), ("import sys; print(sys.version)", [txt("3.9.1")]),
                      ("y", [txt("7")])]), open(a, "w"))
        json.dump(nb([("print(x)", [txt("pandas 3.0 warning :6", "stderr"), txt("1.5 2.5")]),  # stderr noise ignored
                      ("plot()", [err("RuntimeError", "latex could not be found")]),             # not checked, cause named
                      ("import sys; print(sys.version)", [txt("3.13.0")]),                       # environment, skipped
                      ("y", [txt("8")])]), open(b, "w"))                                         # real mismatch
        r = cc.nb_cells(a, b)
        self.assertEqual((r["checked"], r["mismatch"], r["not_checked"]), (3, 1, 1))
        self.assertEqual(r["causes"], {"needs LaTeX (not on the sandbox)": 1})
        self.assertEqual(r["environment_cells"], 1)

    def test_extra_token_in_code_json_is_one_mismatch(self):
        src, work = tempfile.mkdtemp(), tempfile.mkdtemp()
        open(src + "/main.py", "w").write("open('results.txt','w').write('9 1 2 3\\n')\n")
        open(src + "/results.txt", "w").write("1 2 3\n")
        paper = work + "/paper.txt"; open(paper, "w").write("x")
        out = work + "/code.json"
        cc.run(src, paper, work + "/stage", out)
        r = json.load(open(out))
        self.assertEqual(r["mismatches"], 1, r)

    def test_shim_sample_set(self):
        import subprocess
        p = subprocess.run([sys.executable, "-c", "import random; random.seed(1); print(len(random.sample({1,2,3}, 2)))"],
                           env=dict(os.environ, PYTHONPATH=cc.SHIMS), capture_output=True, text=True)
        self.assertEqual(p.stdout.strip(), "2", p.stderr)

if __name__ == "__main__": unittest.main()
