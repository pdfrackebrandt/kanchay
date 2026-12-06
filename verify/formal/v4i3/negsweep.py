"""Negative control over a threshold sweep (EG v4i3 cond 5): each package's saved regenerated tokens vs every OTHER
package's frozen targets; count passes for coverage thresholds x p thresholds. Usage: negsweep.py TARGETS.json DIR..."""
import glob, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "v4i2"))
import targets as T
tg = json.load(open(sys.argv[1]))
toks = {}
for d in sys.argv[2:]:
    for f in glob.glob(os.path.join(d, "*.regen_tokens.json")):
        toks[os.path.basename(f).split(".")[0]] = json.load(open(f))
ms = []
for a, ta in toks.items():
    for b, v in tg.items():
        if a != b and len(v["targets"]) >= 20 and ta:
            ms.append(T.match(v["targets"], ta, seed=b))
grid = {}
for cov in (0.2, 0.3, 0.4, 0.5):
    for p in (1e-2, 1e-4, 1e-6):
        grid["cov>=%.1f,p<%g" % (cov, p)] = sum(1 for m in ms if m["coverage"] >= cov and m["p_value"] < p)
print(json.dumps({"packages_with_tokens": len(toks), "mismatched_pairs": len(ms), "max_coverage": max((m["coverage"] for m in ms), default=None), "passes": grid}, indent=1))
