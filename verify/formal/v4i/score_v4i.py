"""Score code-v4infra next to frozen code-v2 on the 29 held-out public-data packages (unchanged outcome rule).
Usage: python3 v4i/score_v4i.py OUT.json OUT.md   (run from verify/formal). Hand-check verdicts, if any, are read from
results/V4I_HANDCHECK.json ({id: {"full_replication": bool, "note": str}}) and only those count in the headline."""
import collections, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from summarize import wilson

R = os.path.join(HERE, "results")
OUT = ("replicated", "partial", "failed", "could-not-run")
DIRS = {"code_heldout.json": ("code_heldout_code-v2", "code_heldout_code-v4infra"),
        "code_heldout_b2.json": ("code_heldout_b2_code-v2", "code_heldout_b2_code-v4infra")}


def load(d, i):
    p = os.path.join(R, d, "%d.json" % i)
    return json.load(open(p)) if os.path.exists(p) else None


def fix_class(cc):
    if not cc:
        return ""
    s = []
    inf = cc.get("infra_v4i") or {}
    if inf.get("julia_packages"): s.append("E7 julia")
    if (inf.get("pins") or {}).get("differs"): s.append("E8 pins")
    if (cc.get("env_repair") or {}).get("rounds"): s.append("v4 error-driven install")
    return ", ".join(s)


def main(oj, om):
    elig = json.load(open(os.path.join(R, "ELIGIBILITY_22nov.json")))["packages"]
    pub = [(e["manifest"], e["id"]) for e in elig if e["eligible_public_data"]]
    hc_p = os.path.join(R, "V4I_HANDCHECK.json")
    hc = json.load(open(hc_p)) if os.path.exists(hc_p) else {}
    rows, cnt, pend = [], collections.Counter(), []
    for man, i in pub:
        d2, d4 = DIRS[man]
        a, b = load(d2, i), load(d4, i)
        cc = None
        p = os.path.join(R, d4, "%d.code_check.json" % i)
        if os.path.exists(p):
            cc = json.load(open(p))
        if b is None:
            pend.append(i)
        else:
            cnt[b["outcome"]] += 1
        ev = (b or {}).get("evidence") or {}
        rows.append({"id": i, "batch": "b1" if man == "code_heldout.json" else "b2", "v2": a["outcome"] if a else None,
                     "v4infra": b["outcome"] if b else "pending", "reason": (b or {}).get("reason"),
                     "cause": ev.get("could_not_run_cause"), "numbers_compared": ev.get("numbers_compared_to_shipped"),
                     "paper_decimals": "%s/%s" % (ev.get("paper_decimals_found"), ev.get("paper_decimals_of")),
                     "matches_paper": ev.get("matches_paper"), "fix_signals": fix_class(cc),
                     "hand_check": hc.get(str(i))})
    n = len(pub) - len(pend)
    full = sum(1 for r in rows if (r["hand_check"] or {}).get("full_replication"))
    res = {"n_public": len(pub), "scored": n, "pending": pend,
           "v4infra": {k: {"n": cnt.get(k, 0), "wilson95": wilson(cnt.get(k, 0), n) if n else None} for k in OUT},
           "full_replications_hand_checked": {"n": full, "of": len(pub), "wilson95": wilson(full, len(pub))},
           "matches_paper_rule": sum(1 for r in rows if r["matches_paper"]), "rows": rows}
    json.dump(res, open(oj, "w"), indent=1)
    pc = lambda w: "%d-%d%%" % (round(100 * w[0]), round(100 * w[1])) if w else "-"
    L = ["# code-v4infra: rerun after infrastructure fixes (held-out public data, n=%d)" % len(pub), "",
         "Disclosed rerun; NOT a clean held-out estimate (fixes chosen from v2 held-out error classes). Frozen v2 unchanged.", "",
         "Scored %d, pending %d. Full replications of the paper's own numbers (blind hand check): %d of %d (Wilson %s)." % (n, len(pend), full, len(pub), pc(wilson(full, len(pub)))), "",
         "| Outcome | v4infra n (Wilson 95%) |", "|---|---|"]
    for k in OUT:
        L.append("| %s | %d (%s) |" % (k, cnt.get(k, 0), pc(wilson(cnt.get(k, 0), n)) if n else "-"))
    L += ["", "| Package | Batch | v2 | v4infra | Cause / reason | Numbers vs shipped | Paper decimals | Signals | Hand check |", "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        L.append("| %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (r["id"], r["batch"], r["v2"], r["v4infra"], (r["cause"] or r["reason"] or "")[:70],
                                                              r["numbers_compared"], r["paper_decimals"], r["fix_signals"], (r["hand_check"] or {}).get("note", "")[:80]))
    open(om, "w").write("\n".join(L) + "\n")
    print(json.dumps({k: res[k] for k in ("scored", "pending", "full_replications_hand_checked")}), cnt)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
