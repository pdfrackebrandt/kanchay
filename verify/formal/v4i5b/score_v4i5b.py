"""Score the code-v4infra5b rerun (same rules as v4i5/score_v4i5.py, written before any v4infra5b outcome existed; adds
EG round 3 flags: z8b_disk_skip never counts as replicated, z8b_torch_no_date_cap listed as a version departure) of of the 40 held-out packages beside the frozen results (disclosed sensitivity analysis,
never pooled). EG conditions (10 Dec): a replicated label whose shipped-output comparison has mismatches without Z11
counts as partial in the headline until a blind hand check; replications that used a Z10 path substitution, a Z1 version
departure (GitHub / R-universe) or a Z2 overlay are listed separately. Usage: python3 v4i5b/score_v4i5b.py OUT.md OUT.json"""
import glob, json, os, sys
F = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OLD = {"b3": "results/code_heldout_b3_code-v4infra3", "b4": "results/code_heldout_b4_code-v4infra4", "b5": "results/code_heldout_b5_code-v4infra4"}
NEW = {b: "results/code_heldout_%s_code-v4infra5b" % b for b in OLD}
ORDER = ["replicated", "partial", "failed", "could-not-run"]


def load(d, i):
    p = os.path.join(F, d, "%s.json" % i)
    return json.load(open(p)) if os.path.exists(p) else None


def flags(d, i):
    p = os.path.join(F, d, "%s.code_check.json" % i)
    if not os.path.exists(p):
        return {}
    c = json.load(open(p))
    z = c.get("infra_v4i5") or {}
    rp = z.get("rpkg") or {}
    return {"z11_only": bool(c.get("verdict") == "reproduced" and (z.get("z11_raw_mismatches") or 0) > 0),
            "z10_substitution": any("[v4i5-Z10]" in e for e in z.get("z_events") or []),
            "z1_departure": sorted(k for k, v in (rp.get("z1") or {}).items() if v.get("version_departure")),
            "z2_overlay": sorted((rp.get("z2_overlay") or {}).keys()),
            "z11_removed": z.get("z11_removed", 0),
            "z8b_disk_skip": bool(z.get("z8b_disk_skip")),
            "z8b_torch_no_date_cap": bool(z.get("z8b_torch_no_date_cap"))}


rows = []
for b in OLD:
    for f in sorted(glob.glob(os.path.join(F, OLD[b], "*.json"))):
        n = os.path.basename(f)[:-5]
        if not n.isdigit():
            continue
        o, nw = load(OLD[b], n), load(NEW[b], n)
        fl = flags(NEW[b], n) if nw else {}
        head = nw["outcome"] if nw else None
        if head == "replicated" and (fl.get("z11_only") or fl.get("z8b_disk_skip")):
            head = "partial"
        rows.append({"batch": b, "id": n, "old": o["outcome"], "new": nw["outcome"] if nw else "pending",
                     "new_headline": head or "pending", "reason": (nw or {}).get("reason", ""), "flags": fl})
cnt = lambda k: {x: sum(r[k] == x for r in rows) for x in ORDER + ["pending"]}
res = {"n": len(rows), "old": cnt("old"), "new_raw": cnt("new"), "new_headline": cnt("new_headline"),
       "replicated_flagged": [r for r in rows if r["new"] == "replicated" and (r["flags"].get("z10_substitution") or r["flags"].get("z1_departure") or r["flags"].get("z2_overlay") or r["flags"].get("z11_only") or r["flags"].get("z8b_disk_skip") or r["flags"].get("z8b_torch_no_date_cap"))],
       "rows": rows}
json.dump(res, open(sys.argv[2], "w"), indent=1)
L = ["# Held-out 40: frozen result vs code-v4infra5b rerun (sensitivity analysis, not pooled)", "",
     "Fix classes were chosen after seeing these packages' failure categories, so this rerun is not an out-of-sample estimate.", "",
     "| outcome | frozen (v4i3/v4i4) | v4i5b rerun (raw) | v4i5b headline rule |", "|---|---|---|---|"]
for x in ORDER + ["pending"]:
    L.append("| %s | %d | %d | %d |" % (x, res["old"][x], res["new_raw"][x], res["new_headline"][x]))
L += ["", "Headline rule: a replicated label that has mismatches without Z11 counts as partial until a blind hand check; so does a disk-guard skip. Every replicated label still needs a blind hand check before it counts as a full replication.", "",
      "| batch | id | frozen | v4i5b | headline | flags | reason |", "|---|---|---|---|---|---|---|"]
for r in rows:
    fl = r["flags"]
    fs = ",".join(k for k in ("z11_only", "z10_substitution", "z8b_disk_skip", "z8b_torch_no_date_cap") if fl.get(k)) + ("" if not fl.get("z1_departure") else " z1:" + "/".join(fl["z1_departure"])) + ("" if not fl.get("z2_overlay") else " z2:" + "/".join(fl["z2_overlay"]))
    L.append("| %s | %s | %s | %s | %s | %s | %s |" % (r["batch"], r["id"], r["old"], r["new"], r["new_headline"], fs.strip(), r["reason"][:80]))
open(sys.argv[1], "w").write("\n".join(L) + "\n")
print(json.dumps({k: res[k] for k in ("old", "new_raw", "new_headline")}))
