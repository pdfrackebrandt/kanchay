"""Synthetic portal smoke fixture (NOT a paper, never shown in the archive): a 3-file Python package whose script needs a
package that the base toolchain lacks (tabulate), to exercise the sandboxed run -> blinded repair path end to end.
Usage: make_fixture.py OUT.zip"""
import io, sys, zipfile
CODE = '''import os, math
from tabulate import tabulate
rows = [(k, round(math.sqrt(k) * 1.2345, 4), round(math.log(k + 1) / 3.0, 4)) for k in range(1, 9)]
os.makedirs("out", exist_ok=True)
with open("out/table1.txt", "w") as f:
    for k, a, b in rows:
        f.write("%d %.4f %.4f\\n" % (k, a, b))
print(tabulate(rows, headers=["k", "a", "b"]))
'''
import math
ship = "".join("%d %.4f %.4f\n" % (k, round(math.sqrt(k) * 1.2345, 4), round(math.log(k + 1) / 3.0, 4)) for k in range(1, 9))
z = zipfile.ZipFile(sys.argv[1], "w", zipfile.ZIP_DEFLATED)
z.writestr("smoke/README.md", "Smoke fixture. Run: python run.py (requires tabulate). Output: out/table1.txt\n")
z.writestr("smoke/run.py", CODE); z.writestr("smoke/out/table1.txt", ship); z.close()
