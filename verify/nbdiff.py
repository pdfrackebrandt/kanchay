"""Execute-free comparison: numbers in text outputs of each code cell, orig vs rerun notebook."""
import json, sys
sys.path.insert(0, __file__.rsplit('/',1)[0]); from numdiff import compare
def outs(p):
    nb = json.load(open(p)); r = []
    for c in nb["cells"]:
        if c["cell_type"] != "code": continue
        t = ""
        for o in c.get("outputs", []):
            if "text" in o: t += "".join(o["text"])
            elif "data" in o and "text/plain" in o["data"]: t += "".join(o["data"]["text/plain"])
        t = "\n".join(l for l in t.splitlines() if "findfont" not in l and "<Figure size" not in l)
        t = t.replace("np.float64(", "(")
        r.append(t)
    return r
a, b = outs(sys.argv[1]), outs(sys.argv[2]); rtol = float(sys.argv[3]) if len(sys.argv) > 3 else 1e-6
res = []; tot = mm = 0
for i, (x, y) in enumerate(zip(a, b)):
    if not x.strip(): continue
    c = compare(x, y, rtol); tot += c["n_compared"]; mm += c["n_mismatch"]
    res.append({"cell": i, **c})
print(json.dumps({"cells_with_output": len(res), "numbers_compared": tot, "mismatches": mm, "cells": res}))
