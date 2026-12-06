"""Secondary measure 'verified numbers' (PROTOCOL addendum, 23 Nov 19:11; frozen before any b5 outcome).
Usage: python3 b5/score_verified.py RESULTS_DIR [RESULTS_DIR ...] > OUT.json"""
import glob, json, os, re, sys
out = {}
for d in sys.argv[1:]:
    rows = []
    for f in sorted(glob.glob(os.path.join(d, "*.json"))):
        if not re.search(r"/\d+\.json$", f):
            continue
        r = json.load(open(f)); e = r.get("evidence", {}); cc = os.path.join(d, "%s.code_check.json" % r["id"])
        c = json.load(open(cc)) if os.path.exists(cc) else {}
        n_cmp, n_mis = c.get("numbers_compared", 0) or 0, c.get("mismatches", 0) or 0
        n_ship = sum((x.get("n_orig") or 0) for x in c.get("files") or [])
        pt = e.get("paper_target") or {}
        tg, fd = pt.get("targets") or 0, pt.get("found") or 0
        exp = round(tg * (pt.get("chance_rate") or 0), 2)
        flag = bool(tg and (pt.get("p_value") or 1) < 1e-6 and (pt.get("coverage") or 0) >= 0.5)
        vn1 = max(n_cmp - n_mis, 0)
        rows.append({"id": r["id"], "outcome": r["outcome"], "VN1": vn1, "VN1_share": round(vn1 / n_ship, 4) if n_ship else None,
                     "shipped_numbers": n_ship, "VN2": fd, "paper_targets": tg, "VN2_chance": exp, "p": pt.get("p_value"),
                     "paper_number_flag": flag, "partially_verified": bool(vn1 > 0 or flag)})
    out[d] = {"packages": rows, "sum_VN1": sum(x["VN1"] for x in rows), "sum_VN2": sum(x["VN2"] for x in rows),
              "n_partially_verified": sum(x["partially_verified"] for x in rows), "n": len(rows)}
print(json.dumps(out, indent=1))
