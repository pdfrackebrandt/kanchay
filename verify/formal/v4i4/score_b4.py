"""Headline score: frozen code-v4infra4 on the fresh b4 public-data batch (eligible_v4i4_b4 in
results/ELIGIBILITY_b4_v4i4.json). Outcome labels from the frozen rule; headline = blind hand-checked full replications
from results/B4_HANDCHECK.json ({id: {"full_replication": bool, "note": str}}). Paper-target passes are nominations.
Usage: python3 v4i4/score_b4.py OUT.json OUT.md"""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from summarize import wilson
R = os.path.join(HERE, "results")
D = os.path.join(R, "code_heldout_b4_code-v4infra4")
OUT = ("replicated", "partial", "failed", "could-not-run")


def main(oj, om):
    el = [e["id"] for e in json.load(open(os.path.join(R, "ELIGIBILITY_b4_v4i4.json")))["packages"] if e["eligible_v4i4_b4"]]
    hp = os.path.join(R, "B4_HANDCHECK.json")
    hc = json.load(open(hp)) if os.path.exists(hp) else {}
    cnt, rows, pend = collections.Counter(), [], []
    for i in el:
        p = os.path.join(D, "%d.json" % i)
        b = json.load(open(p)) if os.path.exists(p) else None
        if b is None:
            pend.append(i)
        else:
            cnt[b["outcome"]] += 1
        ev = (b or {}).get("evidence") or {}
        pt = ev.get("paper_target") or {}
        rows.append({"id": i, "outcome": b["outcome"] if b else "pending", "reason": (b or {}).get("reason"),
                     "numbers_compared": ev.get("numbers_compared_to_shipped"), "paper_targets": pt.get("targets"),
                     "paper_found": pt.get("found"), "paper_p": pt.get("p_value"), "nominated": ev.get("paper_target_pass"),
                     "hand_check": hc.get(str(i))})
    n = len(el) - len(pend)
    full = sum(1 for r in rows if (r["hand_check"] or {}).get("full_replication"))
    res = {"n_eligible": len(el), "scored": n, "pending": pend,
           "outcomes": {k: {"n": cnt.get(k, 0), "wilson95": wilson(cnt.get(k, 0), n) if n else None} for k in OUT},
           "full_replications_hand_checked": {"n": full, "of": len(el), "wilson95": wilson(full, len(el))}, "rows": rows}
    json.dump(res, open(oj, "w"), indent=1)
    L = ["# code-v4infra4 on fresh b4 public-data batch (headline)", "",
         "Scored %d of %d, pending %d. Blind hand-checked full replications: %d of %d." % (n, len(el), len(pend), full, len(el)), "",
         "| Outcome | n |", "|---|---|"] + ["| %s | %d |" % (k, cnt.get(k, 0)) for k in OUT] + ["",
         "| Package | Outcome | Numbers vs shipped | Paper targets found/of (p) | Nominated | Hand check |", "|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| %s | %s | %s | %s/%s (%s) | %s | %s |" % (r["id"], r["outcome"], r["numbers_compared"], r["paper_found"], r["paper_targets"],
                                                         r["paper_p"], r["nominated"], (r["hand_check"] or {}).get("note", "")[:80]))
    open(om, "w").write("\n".join(L) + "\n")
    print(json.dumps({k: res[k] for k in ("scored", "pending", "full_replications_hand_checked")}), dict(cnt))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
