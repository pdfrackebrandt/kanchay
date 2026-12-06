"""Score remote free referees that answered only part of the 39-claim bench (quota / no-number replies).
Every row is scored on the same subset the model answered, with the 0.5, base-rate, market and stats-only baselines
recomputed on that subset (LOO within the subset). Read-only on the cache; no model calls."""
import json, math, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import bench_referee_lp as B

def main(cache_path, out):
    claims = json.load(open(f"{B.FR}/benchmarks/replication.json"))["claims"]
    cache = json.load(open(cache_path)); models = sorted({k.split("|")[0] for k in cache})
    res = {}
    for m in models:
        sub = [c for c in claims if (cache.get(f"{m}|{c['id']}") or {}).get("p") is not None]
        asked = sum(f"{m}|{c['id']}" in cache for c in claims)
        if len(sub) < 10: res[m] = {"answered": len(sub), "asked": asked, "note": "too few to score"}; continue
        ys = [int(c["replicated"]) for c in sub]; n = len(ys); raw = [cache[f"{m}|{c['id']}"]["p"] for c in sub]
        mk = [c["market_belief"] for c in sub]
        rows = {}
        def add(name, ps):
            rows[name] = {"brier": round(B.brier(ps, ys), 4), "brier_ci": B.ci(ps, ys), "auroc": B.auroc(ps, ys),
                          "vs_0.5": B.paired([.5] * n, ps, ys), "vs_market": B.paired(mk, ps, ys)}
        add("0.5", [.5] * n); add("LOO base rate", [(sum(ys) - y) / (n - 1) for y in ys]); add("market (humans)", mk)
        add("stats only LOO", B.loo([[math.log(c["n_original"]), -math.log10(max(c["p_original_two_sided"], 1e-12))] for c in sub], ys))
        add("model raw", raw); add("model LOO Platt", B.loo([[B.lg(p)] for p in raw], ys))
        res[m] = {"answered": n, "asked": asked, "replicated": sum(ys), "rows": rows}
    json.dump(res, open(out, "w"), indent=1); print(json.dumps(res, indent=1))

if __name__ == "__main__": main(sys.argv[1], sys.argv[2])
