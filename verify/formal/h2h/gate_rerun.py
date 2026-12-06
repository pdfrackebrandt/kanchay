"""Pre-declared gate-only rerun (H2H_22nov.md): for every claim of an arm whose gate or binding audit was unavailable, the
same arm's gate (faithfulness, then the binding audit when the arm has one) runs once more on the unchanged statement; the
binding audit uses h2h/reliable_audit.py (same question, retries over at least 30 minutes before failing closed).
Every claim whose two judges both said FAITHFUL is also re-audited with the same rule, so old and new audit verdicts can be
compared. The result is a second reported line, never merged into the headline. Proofs are not rerun.
Usage: gate_rerun.py MODULE SET.json RESULT_DIR OUT.json [SKIP.json]   (MODULE: formalize_v2, formalize_v3, formalize_v5, formalize_v5s)"""
import importlib, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "v3"))
sys.path.insert(0, os.path.join(HERE, "h2h"))
AUDIT = None


def judges_faithful(rec):
    fa = rec.get("faithfulness") or {}
    return (fa.get("judge_bt") or {}).get("verdict") == "FAITHFUL" and (fa.get("judge_direct") or {}).get("verdict") == "FAITHFUL"


def unavailable(rec):
    why = " ".join(str(x) for x in ((rec.get("faithfulness") or {}).get("why"), rec.get("reason")))
    return "unavailable" in why or "verdict None" in why


def main(module, set_path, result_dir, out_path, skip_path=None):
    sys.argv = [sys.argv[0]]
    M = importlib.import_module(module)
    import formalize as F
    import formalize_v3 as V3
    import defs
    import reliable_audit
    global AUDIT
    AUDIT = reliable_audit.install(qwen_audit=module.startswith("formalize_v5"))
    papers = {p["arxiv"]: p for p in json.load(open(set_path))["papers"]}
    out = []
    skip = {(r["arxiv"], r["label"]) for r in json.load(open(skip_path))} if skip_path and os.path.exists(skip_path) else set()
    for name in sorted(os.listdir(result_dir)):
        if not name.endswith(".json") or name.startswith("_"):
            continue
        for rec in json.load(open(os.path.join(result_dir, name)))["claims"]:
            if (rec["arxiv"], rec["label"]) in skip or not (unavailable(rec) or judges_faithful(rec)):
                continue
            p = papers[rec["arxiv"]]
            c = dict(next(x for x in p["claims"] if x["label"] == rec["label"]))
            if module != "formalize_v2":
                c["defs"] = defs.excerpt(os.path.join(V3.SRC_DIR, p["arxiv"]), c["statement"])
            c["decomp"] = rec.get("decomposition") or []
            st = rec["statement_step"]
            log = out_path + ".raw.jsonl"
            if judges_faithful(rec):
                fa = rec["faithfulness"]
            else:
                fa = F.faithfulness(c, st, log)
            row = {"arxiv": rec["arxiv"], "label": rec["label"], "judges_faithful": judges_faithful({"faithfulness": fa}),
                   "old_audit": (rec.get("faithfulness") or {}).get("audit"), "why": fa.get("why")}
            if row["judges_faithful"] and module != "formalize_v2":
                au = AUDIT(c, st, log, fa)
                row["audit"] = au
                row["faithful"] = bool(au.get("ok"))
            else:
                row["faithful"] = bool(fa.get("faithful"))
            out.append(row)
            print(row["arxiv"], row["label"], row["faithful"], flush=True)
    json.dump(out, open(out_path, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main(*sys.argv[1:6])
