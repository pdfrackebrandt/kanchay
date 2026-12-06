"""Render the INTERIM held-out summary (markdown) from interim.py JSON. Usage: interim_md.py INTERIM.json STAMP > OUT.md"""
import json, sys


def pct(ci):
    return "%.0f–%.0f%%" % (100 * ci[0], 100 * ci[1])


def lean_rows(L):
    out = ["| Lean run | Papers scored (pending) | Claims attempted | Proved | Disproved | Could-not-prove | Could-not-state | Faithful statements | Proofs rejected as unfaithful |",
           "|---|---|---|---|---|---|---|---|---|"]
    names = {"v1_b1": "v1, batch 1", "v2_b1": "v2, batch 1", "v2_b2": "v2, batch 2", "v2_pooled": "v2, pooled"}
    for k, label in names.items():
        x = L[k]
        o = x["outcomes"]
        cell = lambda c: "%d (%s)" % (o[c]["n"], pct(o[c]["wilson95"]))
        out.append("| %s | %d (%d) | %s | %s | %s | %s | %s | %d (%s) | %d%s |" % (
            label, x["papers_scored"], len(x["papers_pending"]), x["coverage_attempted_of_scored"], cell("proved"), cell("disproved"),
            cell("could-not-prove"), cell("could-not-state"), x["faithful_statements"]["n"], pct(x["faithful_statements"]["wilson95"]),
            x["proofs_rejected_unfaithful"], "" if k == "v1_b1" else " (1-attempt probe)"))
    return out


def funnel_rows(L):
    out = ["| Lean run | Claims | Statement compiled | Vacuous | Judged unfaithful | Faithful | Could-not-state reasons |", "|---|---|---|---|---|---|---|"]
    for k in ("v1_b1", "v2_b1", "v2_b2", "v2_pooled"):
        f = L[k]["funnel"]
        out.append("| %s | %d | %d | %d | %d | %d | %s |" % (k.replace("_", ", "), f["claims"], f["statement_elaborated"], f["vacuous"], f["judged_unfaithful"], f["faithful"],
                                                          "; ".join("%s %d" % kv for kv in sorted(L[k]["could_not_state_reasons"].items()))))
    return out


def code_rows(C, subset):
    out = ["| Code run | Packages | Replicated | Partial | Failed | Could-not-run | Excluded (private/proprietary data) | Pending |", "|---|---|---|---|---|---|---|---|"]
    names = [("v1_b1", "v1, batch 1"), ("v2_b1", "v2, batch 1"), ("v2_b1_without_contaminated", "v2, batch 1 without 23195869"),
             ("v1_b2", "v1, batch 2"), ("v2_b2", "v2, batch 2"), ("v1_pooled", "v1, pooled"), ("v2_pooled", "v2, pooled"),
             ("v2_pooled_without_contaminated", "v2, pooled without 23195869")]
    for k, label in names:
        x = C[k]
        t = x[subset]
        o = t["outcomes"]
        cell = lambda c: "%d (%s)" % (o[c]["n"], pct(o[c]["wilson95"]))
        out.append("| %s | %d | %s | %s | %s | %s | %s | %d |" % (label, t["n"], cell("replicated"), cell("partial"), cell("failed"), cell("could-not-run"),
                                                               x["excluded_private_or_proprietary"] if subset == "public_data_subset" else "-", len(x["pending"])))
    return out


def main(path, stamp):
    d = json.load(open(path))
    L, C = d["lean"], d["code"]
    print("\n".join(["# INTERIM held-out results (%s)" % stamp, "",
                     "INTERIM: some held-out runs are still going. Every number below comes from frozen result files that were already finished at the stamp time. Intervals are Wilson 95%. The local model is Qwen 3.8 27B.", "",
                     "## Lean track (claims; outcome counts with Wilson 95% intervals)", ""] + lean_rows(L) +
                    ["", "Lean funnel (one denominator: all scored claims):", ""] + funnel_rows(L) +
                    ["", "## Code track, headline: public-data subset (packages)", ""] + code_rows(C, "public_data_subset") +
                    ["", "## Code track, all packages", ""] + code_rows(C, "all_packages")))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
