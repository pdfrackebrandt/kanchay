"""Verified archive: REAL completed Kanchay results only, read from the run artefacts on disk (read-only). Every entry carries
the path of the file it came from. Nothing is typed in by hand except the pointer to the published-table dev validation
(v5/DEV_A_VALIDATION.json), which is itself a pipeline output.
Usage: archive.py  (prints the archive JSON)"""
import glob, json, os
FORMAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "formal")
RUNS = "/workspace/lean_eval/runs"
BATCHES = [("held-out b3 (v4i5b)", "results/code_heldout_b3_code-v4infra5b", "sets/code_heldout_b3.json"),
           ("held-out b4 (v4i5b)", "results/code_heldout_b4_code-v4infra5b", "sets/code_heldout_b4.json"),
           ("held-out b5 (v4i5b)", "results/code_heldout_b5_code-v4infra5b", "sets/code_heldout_b5.json")]


def badge_of(outcome, ev, paper_full=False):
    if outcome == "replicated" and (ev.get("numbers_compared_to_shipped") or 0) and ev.get("code_check_verdict") == "reproduced":
        return "KANCHAY VERIFIED"
    if outcome == "replicated" or paper_full:
        return "PAPER-VERIFIED"
    return {"partial": "PARTIAL", "failed": "FAILED"}.get(outcome, "COULD NOT RUN")


def _titles(man):
    try:
        return {str(r["id"]): r.get("title") for r in json.load(open(os.path.join(FORMAL, man)))["records"]}
    except Exception:
        return {}


def _row(key, batch, d, src, title=None, **extra):
    ev = d.get("evidence") or {}
    pt = ev.get("paper_target") or {}
    r = {"key": key, "id": str(d.get("id")), "doi": "10.5281/zenodo.%s" % d.get("id"), "title": title or d.get("title"), "batch": batch,
         "runner": d.get("version"), "outcome": d.get("outcome"), "reason": d.get("reason"), "seconds": d.get("seconds"),
         "shipped": {"compared": ev.get("numbers_compared_to_shipped") or 0, "mismatches": ev.get("mismatches") or 0},
         "runs": ev.get("runs"), "failed_runs": ev.get("failed_runs"), "could_not_run_cause": ev.get("could_not_run_cause"),
         "tables": {"targets": pt.get("targets") or 0, "found": pt.get("found"), "chance_rate": pt.get("chance_rate"), "p_value": pt.get("p_value")} if pt.get("targets") else None,
         "source": src}
    r.update(extra)
    r["badge"] = badge_of(r["outcome"], ev)
    return r


def build():
    rows = []
    # Dev reference package: Measuring Markets for Network Goods, v5.2 runner, plus the v5 published-table dev validation
    p = "/workspace/repro/v5dev/det52/21419250.json"
    if os.path.exists(p):
        d = json.load(open(p)); a = json.load(open(os.path.join(FORMAL, "v5", "DEV_A_VALIDATION.json")))["own"].get("21419250")
        r = _row("dev-21419250", "dev reference (v5.2 runner)", d, p)
        if a:
            r["tables"] = {"targets": a["targets"], "found": a["found"], "chance_rate": a["chance_rate"], "p_value": a["p_value"], "label": a["label"],
                           "source": os.path.join(FORMAL, "v5", "DEV_A_VALIDATION.json"), "note": "regenerated tokens from the dev v4i4 run"}
        rows.append(r)
    head = {}
    hp = os.path.join(FORMAL, "results", "HELDOUT40_V4I5B.json")
    if os.path.exists(hp):
        head = {str(x["id"]): x for x in json.load(open(hp)).get("rows", [])}
    for batch, d_, man in BATCHES:
        t = _titles(man)
        for f in sorted(glob.glob(os.path.join(FORMAL, d_, "*.json"))):
            b = os.path.basename(f)
            if b.count(".") != 1 or not b.split(".")[0].isdigit():
                continue
            d = json.load(open(f)); h = head.get(str(d.get("id")), {})
            r = _row("%s-%s" % (d_.split("_")[2], d["id"]), batch, d, f, t.get(str(d["id"])))
            if h.get("new_headline") and h["new_headline"] != d.get("outcome"):
                r["headline_outcome"] = h["new_headline"]
            rows.append(r)
    t = _titles("sets/code_heldout_b6c.json")
    for f in sorted(glob.glob(os.path.join(RUNS, "b6c_v52", "det", "*.json"))):
        b = os.path.basename(f)
        if b.count(".") != 1:
            continue
        d = json.load(open(f)); rid = str(d["id"])
        r = _row("b6c-" + rid, "held-out b6c (v5.2, open-access)", d, f, t.get(rid))
        rp, sp = os.path.join(RUNS, "b6c_v52", "rep", rid + ".json"), os.path.join(RUNS, "b6c_v52", "rep", rid + ".repair_summary.json")
        if os.path.exists(rp) and os.path.exists(sp):
            rr = json.load(open(rp)); s = json.load(open(sp))
            r["repair"] = {"outcome": rr.get("outcome"), "rounds": len(s.get("rounds") or []), "skipped": s.get("skipped"), "stopped": s.get("stopped"),
                           "source": rp, "model": "Qwen 3.8 27B"}
        else:
            r["repair"] = {"pending": True}
        rows.append(r)
    order = {"KANCHAY VERIFIED": 0, "PAPER-VERIFIED": 1, "PARTIAL": 2, "FAILED": 3, "COULD NOT RUN": 4}
    rows.sort(key=lambda r: (order[r["badge"]], r["batch"], r["id"]))
    from collections import Counter
    return {"entries": rows, "counts": dict(Counter(r["badge"] for r in rows)), "n": len(rows)}


if __name__ == "__main__":
    a = build(); print(json.dumps({"n": a["n"], "counts": a["counts"]}))
