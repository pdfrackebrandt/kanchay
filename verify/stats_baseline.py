"""Stats-only replication baseline (no LLM): logistic regression on the paper's own reported headline sample size
and two-sided p-value, fitted on a 39-claim replication benchmark from a sibling project (not released) (read-only). LOO performance on that
benchmark comes from bench_referee_lp.py (bench_lp.json), copied into stats_baseline.json together with the
coefficients so the web UI shows the track record from stored numbers, never typed-in ones.
Usage: python stats_baseline.py /work/repro/bench_lp.json   (writes verify/stats_baseline.json)"""
import json, math, os, sys
sys.path.insert(0, os.path.dirname(__file__))
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "stats_baseline.json")

def feats(n, p): return [1.0, math.log(n), -math.log10(max(p, 1e-12))]

def predict(n, p, path=OUT):
    """P(replicates) from reported n and p, or None if they are missing/implausible or no fit is stored."""
    try: n, p = float(n), float(p)
    except Exception: return None
    if not (n >= 2 and 0 < p <= 1) or not os.path.exists(path): return None
    w = json.load(open(path))["coef"]
    return 1 / (1 + math.exp(-sum(a * b for a, b in zip(w, feats(n, p)))))

def main(bench_json):
    from bench_referee_lp import FR, logit_fit
    claims = json.load(open(f"{FR}/benchmarks/replication.json"))["claims"]
    X = [feats(c["n_original"], c["p_original_two_sided"]) for c in claims]; y = [int(c["replicated"]) for c in claims]
    b = json.load(open(bench_json)); rows = b["rows"]
    pick = lambda pre: next((dict(v, name=k) for k, v in rows.items() if k.startswith(pre)), None)
    track = [r for r in [pick("0.5"), pick("stats only"), pick("ensemble LOO Platt"), pick("prediction market")] if r]
    keep = ("name", "brier", "brier_ci", "auroc", "vs_0.5")
    json.dump({"coef": [round(w, 6) for w in logit_fit(X, y)], "features": "intercept, ln n, -log10 p",
               "bench": {"n": b["n"], "replicated": b["replicated"], "source": "sibling-project replication benchmark (not released) (39 claims)",
                         "rows": [{k: r[k] for k in keep if k in r} for r in track]}}, open(OUT, "w"), indent=1)
    print(open(OUT).read())

if __name__ == "__main__": main(sys.argv[1])
