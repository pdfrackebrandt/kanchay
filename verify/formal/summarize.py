"""Counts and Wilson 95% intervals from frozen result files. Usage: summarize.py lean|code RESULTS_DIR"""
import glob, json, math, os, random, sys, collections


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - h), 3), round(min(1.0, c + h), 3))


def cluster_ci(groups, outcome, reps=2000, seed=20261001):
    """Paper-level cluster bootstrap 95% interval for the share of claims with this outcome."""
    keys = sorted(groups)
    if not keys:
        return (0.0, 0.0)
    rng = random.Random(seed)
    vals = []
    for _ in range(reps):
        pick = [keys[rng.randrange(len(keys))] for _ in keys]
        n = sum(len(groups[k]) for k in pick)
        k = sum(sum(1 for r in groups[x] if r["outcome"] == outcome) for x in pick)
        vals.append(k / n if n else 0.0)
    vals.sort()
    return (round(vals[int(0.025 * reps)], 3), round(vals[int(0.975 * reps) - 1], 3))


def lean(d):
    recs = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        recs += json.load(open(f))["claims"]
    n = len(recs)
    cnt = collections.Counter(r["outcome"] for r in recs)
    per = collections.defaultdict(collections.Counter)
    for r in recs:
        per[r["arxiv"]][r["outcome"]] += 1
    groups = collections.defaultdict(list)
    for r in recs:
        groups[r["arxiv"]].append(r)
    stated = [r for r in recs if (r.get("statement_step") or {}).get("ok")]
    faithful = [r for r in stated if (r.get("faithfulness") or {}).get("faithful")]
    reasons = collections.Counter()
    for r in recs:
        if r["outcome"] == "could-not-state":
            why = r.get("reason", "")
            reasons["unfaithful" if "unfaithful" in why else "declined" if "model:" in why else "did not elaborate" if "elaborate" in why else why[:60]] += 1
    return {"papers": len(per), "claims": n,
            "outcomes": {k: {"n": cnt.get(k, 0), "share": round(cnt.get(k, 0) / n, 3) if n else 0, "wilson95": wilson(cnt.get(k, 0), n),
                             "paper_cluster_bootstrap95": cluster_ci(groups, k)}
                         for k in ("proved", "disproved", "could-not-prove", "could-not-state")},
            "headline_denominator": "all claims",
            "statements_elaborated": len(stated), "statements_faithful": len(faithful),
            "vacuous": sum(1 for r in recs if r.get("vacuity")),
            "proofs_rejected_unfaithful": sum(1 for r in recs if r.get("rejected_unfaithful_proof")),
            "disproofs_rejected_unfaithful": sum(1 for r in recs if r.get("rejected_unfaithful_disproof")),
            "could_not_state_reasons": dict(reasons), "per_paper": {k: dict(v) for k, v in per.items()}}


def code(d):
    recs = [json.load(open(f)) for f in sorted(glob.glob(os.path.join(d, "*.json"))) if not f.endswith(".code_check.json")]
    n = len(recs)
    cnt = collections.Counter(r["outcome"] for r in recs)
    return {"papers": n, "outcomes": {k: {"n": cnt.get(k, 0), "share": round(cnt.get(k, 0) / n, 3) if n else 0, "wilson95": wilson(cnt.get(k, 0), n)}
                                      for k in ("replicated", "partial", "failed", "could-not-run")},
            "per_paper": [{"id": r["id"], "outcome": r["outcome"], "reason": r["reason"], "seconds": r.get("seconds")} for r in recs]}


if __name__ == "__main__":
    print(json.dumps((lean if sys.argv[1] == "lean" else code)(sys.argv[2]), indent=1, ensure_ascii=False))
