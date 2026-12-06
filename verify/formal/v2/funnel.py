"""Lean-track funnel over one frozen results directory, with a single denominator (all claims in the set)."""
import glob, json, math, os, sys
from collections import Counter


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 4), round(min(1.0, c + h), 4))


def main(set_json, out_dir):
    papers = json.load(open(set_json))["papers"]
    n_claims = sum(len(p["claims"]) for p in papers)
    recs = []
    done = 0
    for p in papers:
        f = os.path.join(out_dir, "%s.json" % p["arxiv"])
        if os.path.exists(f):
            done += 1
            recs += json.load(open(f))["claims"]
    f = Counter()
    vac = Counter()
    for r in recs:
        st = r.get("statement_step") or {}
        if not st.get("ok"):
            f["not_elaborated_or_declined"] += 1
            continue
        f["elaborated"] += 1
        if r.get("vacuity"):
            vac[r["vacuity"].split(" (")[0]] += 1
            f["vacuous"] += 1
        elif not (r.get("faithfulness") or {}).get("faithful"):
            f["judged_unfaithful"] += 1
        else:
            f["faithful"] += 1
        if r.get("rejected_unfaithful_proof"):
            f["proof_rejected_as_unfaithful"] += 1
        if r.get("rejected_unfaithful_disproof"):
            f["disproof_rejected_as_unfaithful"] += 1
    out = Counter(r["outcome"] for r in recs)
    n = len(recs)
    print(json.dumps({"papers_done": done, "papers": len(papers), "claims_done": n, "claims_in_set": n_claims,
                      "outcomes": {k: {"n": out.get(k, 0), "wilson95": wilson(out.get(k, 0), n)} for k in ("proved", "disproved", "could-not-prove", "could-not-state")},
                      "funnel": dict(f), "vacuous_by_reason": dict(vac)}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
