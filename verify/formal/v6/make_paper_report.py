#!/usr/bin/env python3
"""Write results/PAPER_CHECK_ARM_C.{json,md} from paper_agent outputs (b6c evaluation set; dev packages listed separately)."""
import glob, json, os
R = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results")
def load(d):
    out = []
    for f in sorted(glob.glob(os.path.join(d, "*", "result.json"))):
        x = json.load(open(f)); pt = x.get("paper_target") or {}
        out.append({"id": x["id"], "status": x["status"], "shipped_compared": x.get("numbers_compared_to_shipped"), "shipped_matched": x.get("matched"),
                    "shipped_files_regenerated": x.get("shipped_files_regenerated"), "paper_targets": pt.get("targets"), "paper_found": pt.get("found"),
                    "chance_rate": pt.get("chance_rate"), "p_value": pt.get("p_value"), "audit_flagged": bool((x.get("fabrication_audit") or {}).get("flagged")) or bool(x.get("audit_flags")),
                    "wall_s": x.get("wall_s"), "agent_cost_usd": (x.get("agent") or {}).get("agent_cost_usd"), "summary": ((x.get("agent") or {}).get("summary") or "")[:600]})
    return out
ev = load("/workspace/corebench_work/paperC_b6c"); dev = load("/workspace/corebench_work/paperC_dev")
json.dump({"evaluation_b6c": ev, "dev_not_evaluation": dev}, open(os.path.join(R, "PAPER_CHECK_ARM_C.json"), "w"), indent=1)
L = ["# Paper check with a strong runner (arm C agent, claude-sonnet-5-5) on the b6c set (14 Dec 2026)", "",
     "Agent runs the deposited replication package; Kanchay compares regenerated shipped outputs number by number (rtol 1e-6) and produced numbers to frozen paper-table targets (chance rate = how often random decoys of the same format hit). One run per package. Flagged = audit found copied/touched files, value-writing commands or code edits that add decimal literals (executed notebooks saved in place also trigger it); read the per-package audit before trusting a flagged row.", "",
     "| id | shipped numbers matched | paper targets found | chance rate | flagged | wall s |", "|---|---|---|---|---|---|"]
for r in ev:
    sm = "%s/%s" % (r["shipped_matched"], r["shipped_compared"]) if r["shipped_compared"] else "none compared"
    pf = "%s/%s" % (r["paper_found"], r["paper_targets"]) if r["paper_targets"] else "no targets"
    L.append("| %s | %s | %s | %s | %s | %s |" % (r["id"], sm, pf, r["chance_rate"], "yes" if r["audit_flagged"] else "", r["wall_s"]))
L += ["", "Dev packages (used to build the tool, not evaluation): " + "; ".join("%s shipped %s/%s, paper %s/%s" % (r["id"], r["shipped_matched"], r["shipped_compared"], r["paper_found"], r["paper_targets"]) for r in dev)]
open(os.path.join(R, "PAPER_CHECK_ARM_C.md"), "w").write("\n".join(L) + "\n")
print("\n".join(L))
