"""Brier-score ledger predictions against resolved outcomes.
outcomes.jsonl lines: {"pdf_sha256" or "paper_sha256":..., "question":..., "outcome": 0|1, "source": "...",
optional "resolved_at": "..."}.
Usage: score.py ledger.jsonl outcomes.jsonl"""
import json, sys, collections, random

# Same helper as bench_referee.py:13-16 (copied so this script does not import the bench).
def boot(ps, ys, base, reps=2000):
    rng = random.Random(7); n = len(ys); d = [(p - y) ** 2 - (b - y) ** 2 for p, b, y in zip(ps, base, ys)]
    bs = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(reps))
    return [round(bs[int(.025 * reps)], 4), round(bs[int(.975 * reps)], 4)]

def _num(p):
    if isinstance(p, bool) or not isinstance(p, (int, float)): return None
    return float(p)

def _paper(r):
    return r.get("paper_sha256") or r.get("pdf_sha256")

def _when(r):
    return r.get("time") or r.get("ts")

def _forecasts(r):
    """Yield (referee, paper, question, p, time) from an old-schema or new-schema line."""
    if r.get("calls"):
        ref, paper, t = r.get("referee"), _paper(r), _when(r)
        for q, p in r["calls"].items():
            yield ref, paper, q, _num(p), t
        return
    if "probability" in r or r.get("claim_id"):
        q = r.get("question")
        if not q and r.get("claim_id") and ":" in r["claim_id"]:
            q = r["claim_id"].split(":", 1)[1]
        yield r.get("model") or r.get("referee"), _paper(r), q, _num(r.get("probability")), _when(r)

def _outcomes(path):
    out = {}
    with open(path) as f:
        for o in map(json.loads, f):
            paper = _paper(o)
            out[(paper, o["question"])] = o
    return out

def _usable(t, resolved_at):
    if not resolved_at: return True
    return bool(t) and t < resolved_at

def score(ledger, outcomes):
    """Return {referee: {n, brier, baseline, diff_ci, unscored, ps, ys}} and a total unscored count."""
    O = _outcomes(outcomes)
    acc = collections.defaultdict(list)   # referee -> (p, y)
    uns = collections.defaultdict(int)
    with open(ledger) as f:
        for line in f:
            if not line.strip(): continue
            r = json.loads(line)
            rows = list(_forecasts(r))
            if not rows:
                uns[r.get("model") or r.get("referee") or "?"] += 1
                continue
            for ref, paper, q, p, t in rows:
                ref = ref or "?"
                o = O.get((paper, q))
                if p is None or o is None or not _usable(t, o.get("resolved_at")):
                    uns[ref] += 1
                    continue
                acc[ref].append((p, o["outcome"]))
    res = {}
    for k, pairs in acc.items():
        ps, ys = [p for p, _ in pairs], [y for _, y in pairs]
        b = sum((p - y) ** 2 for p, y in pairs) / len(pairs)
        res[k] = {"n": len(pairs), "brier": b, "baseline": 0.25,
                  "diff_ci": boot(ps, ys, [0.5] * len(ys)), "unscored": uns.get(k, 0)}
    for k, u in uns.items():
        if k not in res:
            res[k] = {"n": 0, "brier": None, "baseline": 0.25, "diff_ci": None, "unscored": u}
    return res

def report(res):
    lines = []
    for k in sorted(res):
        r = res[k]
        if r["n"]:
            lines.append(f"{k}\tn={r['n']}\tBrier={r['brier']:.4f}\tbaseline=0.2500\tdiff_ci={r['diff_ci']}\tunscored={r['unscored']}")
        else:
            lines.append(f"{k}\tn=0\tBrier=-\tbaseline=0.2500\tdiff_ci=-\tunscored={r['unscored']}")
    return "\n".join(lines)

if __name__ == "__main__":
    print(report(score(sys.argv[1], sys.argv[2])))
