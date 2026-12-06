"""FINAL held-out scoring (code v2 b1+b2 complete). Thin wrapper over v2/interim.py (same record loading,
same tables, same Wilson intervals); adds a code funnel, a v1-vs-v2 per-package diff, evidence spot-checks of
every 'replicated' record, and disclosures. Read-only over results/. Usage: final.py > results/HELDOUT_V2_FINAL_22nov.json"""
import collections, io, json, os, re, sys, contextlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import interim
from interim import R, code_recs, code_table, CONTAMINATED, wilson


def code_funnel(recs, elig):
    out = {}
    for name, rs in (("all_packages", recs), ("public_data_subset", [r for r in recs if elig.get(r["id"], True)])):
        ran = [r for r in rs if r["outcome"] != "could-not-run"]
        cmp_ = [r for r in rs if ((r.get("evidence") or {}).get("numbers_compared_to_shipped") or 0) > 0]
        rep = [r for r in rs if r["outcome"] == "replicated"]
        out[name] = {"packages": len(rs), "produced_comparable_output": len(ran), "numbers_compared_gt0": len(cmp_),
                     "replicated_or_partial": sum(1 for r in rs if r["outcome"] in ("replicated", "partial")), "replicated": len(rep),
                     "matches_paper": sum(1 for r in rs if (r.get("evidence") or {}).get("matches_paper"))}
    return out


def spot_check(out_dir, r):
    """A 'replicated' claim is false if the frozen code_check does not support it."""
    cc = json.load(open(os.path.join(R, out_dir, "%d.code_check.json" % r["id"])))
    ev = r.get("evidence") or {}
    files = cc.get("files", [])
    raw_mm = sum(f.get("n_mismatch", 0) for f in files)
    unstable = cc.get("numbers_unstable", 0)
    ok = (cc.get("verdict") == "reproduced" and ev.get("mismatches") == 0 and cc.get("numbers_compared", 0) > 0
          and ev.get("numbers_compared_to_shipped") == cc.get("numbers_compared") and all(x.get("rc") == 0 for x in cc.get("runs", []))
          and raw_mm == unstable)
    return {"id": r["id"], "dir": out_dir, "claim_supported_by_code_check": ok, "verdict": cc.get("verdict"), "why": cc.get("why"),
            "numbers_compared": cc.get("numbers_compared"), "raw_mismatches": raw_mm, "numbers_unstable_excluded": unstable,
            "numbers_not_regenerated": cc.get("numbers_not_regenerated"), "files_compared": [f["file"] for f in files],
            "entry_cmd": [x.get("cmd", "").split("&& ")[-1] for x in cc.get("runs", [])],
            "public_data": None, "contaminated": r["id"] in CONTAMINATED}


def main():
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        interim.main()
    out = json.loads(buf.getvalue())
    out["label"] = "FINAL (code v2 b1+b2 complete; Lean v2 b1+b2 complete)"
    elig = {p["id"]: p["eligible_public_data"] for p in json.load(open(os.path.join(R, "ELIGIBILITY_22nov.json")))["packages"]}
    dirs = {("v1", "b1"): ("code_heldout.json", "code_heldout_code-v1", None), ("v2", "b1"): ("code_heldout.json", "code_heldout_code-v2", "code_heldout_code-v2_rerun"),
            ("v1", "b2"): ("code_heldout_b2.json", "code_heldout_b2_code-v1", None), ("v2", "b2"): ("code_heldout_b2.json", "code_heldout_b2_code-v2", None)}
    C = {k: code_recs(*v) for k, v in dirs.items()}
    out["code_funnel"] = {}
    for v in ("v1", "v2"):
        out["code_funnel"]["%s_b2" % v] = code_funnel(C[(v, "b2")][0], elig)
        out["code_funnel"]["%s_pooled" % v] = code_funnel(C[(v, "b1")][0] + C[(v, "b2")][0], elig)
    diff = []
    for b in ("b1", "b2"):
        o1 = {r["id"]: r["outcome"] for r in C[("v1", b)][0]}
        for r in C[("v2", b)][0]:
            if o1.get(r["id"]) != r["outcome"]:
                diff.append({"batch": b, "id": r["id"], "v1": o1.get(r["id"]), "v2": r["outcome"], "public": elig.get(r["id"], True)})
    out["code_v1_vs_v2_changes"] = diff
    checks = []
    for (v, b), (m, d, rr) in dirs.items():
        for r in C[(v, b)][0]:
            if r["outcome"] == "replicated":
                s = spot_check(rr if r.get("infra_rerun") else d, r)
                s["public_data"] = elig.get(r["id"], True)
                checks.append(s)
    out["replicated_spot_checks"] = checks
    out["false_replicated_claims"] = [c["id"] for c in checks if not c["claim_supported_by_code_check"]]
    out["lean_verified_claims"] = {k: x["outcomes"]["proved"]["n"] + x["outcomes"]["disproved"]["n"] for k, x in out["lean"].items()}
    pat = re.compile(r"Errno 28|No space left|Resource temporarily unavailable|Cannot allocate memory|MemoryError|std::bad_alloc")
    flags = []
    for (v, b), (m, d, rr) in dirs.items():
        for r in C[(v, b)][0]:
            f = os.path.join(R, d, "%d.code_check.json" % r["id"])
            if r["outcome"] == "could-not-run" and os.path.exists(f):
                hits = sorted(set(pat.findall(open(f).read())))
                if hits:
                    flags.append({"run": "%s_%s" % (v, b), "id": r["id"], "outcome": r["outcome"], "public": elig.get(r["id"], True), "resource_errors": hits})
    out["resource_error_flags"] = flags
    out["pending_infra"] = {"20442708": "code v2 b1 could-not-run includes ENOSPC (Errno 28) during pip install; infrastructure failure, rerun under frozen v2 pending (needs >= 5 GB free; not started). Excluded from the public-data headline by the eligibility rule."}
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
