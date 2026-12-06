"""Negative control for the paper-target match: each package's saved regenerated tokens against every OTHER package's
frozen targets. A pass (targets >= 20, coverage >= 0.5, p < 1e-6) on a mismatched pair is a false positive.
Usage: negcontrol.py TARGETS.json OUT_DIR [OUT_DIR ...]"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import targets as T

tg = json.load(open(sys.argv[1]))
toks = {}
for d in sys.argv[2:]:
    for f in glob.glob(os.path.join(d, "*.regen_tokens.json")):
        toks[os.path.basename(f).split(".")[0]] = json.load(open(f))
rows, fp, own = [], 0, {}
for a, ta in toks.items():
    for b, v in tg.items():
        if len(v["targets"]) < 20 or not ta:
            continue
        m = T.match(v["targets"], ta, seed=b)
        ok = m["coverage"] >= 0.5 and m["p_value"] < 1e-6
        if a == b:
            own[a] = {**m, "pass": ok}
        else:
            fp += ok
            rows.append((a, b, m["coverage"], m["p_value"], ok))
print(json.dumps({"packages_with_tokens": len(toks), "mismatched_pairs": len(rows), "false_passes": fp, "own_match": own}, indent=1))
