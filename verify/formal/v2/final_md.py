"""Render the FINAL held-out summary from final.py JSON, reusing the interim_md tables. Usage: final_md.py FINAL.json STAMP > OUT.md"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from interim_md import lean_rows, funnel_rows, code_rows, pct


def main(path, stamp):
    d = json.load(open(path))
    L, C, F = d["lean"], d["code"], d["code_funnel"]
    hl = lambda k, s: C[k][s]["outcomes"]
    fr = ["| Code run | Subset | Packages | Produced comparable output | Numbers compared > 0 | Replicated or partial | Replicated | Matches paper |", "|---|---|---|---|---|---|---|---|"]
    for k in ("v1_b2", "v2_b2", "v1_pooled", "v2_pooled"):
        for s in ("public_data_subset", "all_packages"):
            x = F[k][s]
            fr.append("| %s | %s | %d | %d | %d | %d | %d | %d |" % (k.replace("_", ", "), s.replace("_", " "), x["packages"], x["produced_comparable_output"],
                                                                 x["numbers_compared_gt0"], x["replicated_or_partial"], x["replicated"], x["matches_paper"]))
    ch = ["| Batch | Package | v1 | v2 | Public data |", "|---|---|---|---|---|"] + [
        "| %s | %d | %s | %s | %s |" % (c["batch"], c["id"], c["v1"], c["v2"], "yes" if c["public"] else "no") for c in d["code_v1_vs_v2_changes"]]
    sc = []
    for c in d["replicated_spot_checks"]:
        sc.append("- %d (%s): supported by the frozen code check = %s. Verdict %s (%s); %d numbers compared, %d raw mismatches, all %d flagged run-to-run unstable and excluded by the frozen rule; %d shipped numbers were not regenerated. Compared files: %s. Entry: `%s`. Public data: %s. Contaminated: %s." % (
            c["id"], c["dir"], c["claim_supported_by_code_check"], c["verdict"], c["why"], c["numbers_compared"], c["raw_mismatches"], c["numbers_unstable_excluded"],
            c["numbers_not_regenerated"], ", ".join(c["files_compared"]), " ".join(c["entry_cmd"]), c["public_data"], c["contaminated"]))
    rf = ["  - %s %d (%s data): %s" % (f["run"], f["id"], "public" if f["public"] else "excluded", ", ".join(f["resource_errors"])) for f in d["resource_error_flags"]]
    p2, a2, pp, ap = hl("v2_b2", "public_data_subset"), hl("v2_b2", "all_packages"), hl("v2_pooled", "public_data_subset"), hl("v2_pooled", "all_packages")
    p1 = hl("v1_pooled", "public_data_subset")
    lp = L["v2_pooled"]
    lines = ["# FINAL held-out results, frozen v2 (%s)" % stamp, "",
             "All held-out runs for frozen v2 are finished: code batch 1 (12 packages) and batch 2 (34), Lean batch 1 (54 claims) and batch 2 (141). Every number comes from the frozen result files, scored by `v2/final.py`, which reuses `v2/interim.py`. Intervals are Wilson 95%. The local model is Qwen 3.8 27B.", "",
             "## Headline", "",
             "- Code v2, public-data subset, pooled (n=%d): replicated %d (%s), partial %d (%s), failed %d (%s), could-not-run %d (%s). v1 on the same packages: replicated %d (%s), partial %d (%s)." % (
                 C["v2_pooled"]["public_data_subset"]["n"], pp["replicated"]["n"], pct(pp["replicated"]["wilson95"]), pp["partial"]["n"], pct(pp["partial"]["wilson95"]),
                 pp["failed"]["n"], pct(pp["failed"]["wilson95"]), pp["could-not-run"]["n"], pct(pp["could-not-run"]["wilson95"]),
                 p1["replicated"]["n"], pct(p1["replicated"]["wilson95"]), p1["partial"]["n"], pct(p1["partial"]["wilson95"])),
             "- Code v2, batch 2 only, public data (n=%d): replicated %d (%s), partial %d (%s), could-not-run %d (%s)." % (
                 C["v2_b2"]["public_data_subset"]["n"], p2["replicated"]["n"], pct(p2["replicated"]["wilson95"]), p2["partial"]["n"], pct(p2["partial"]["wilson95"]),
                 p2["could-not-run"]["n"], pct(p2["could-not-run"]["wilson95"])),
             "- Code v2, all packages, pooled (n=%d): replicated %d (%s; it is 23195869, contaminated and not public-data), partial %d (%s), could-not-run %d (%s)." % (
                 C["v2_pooled"]["all_packages"]["n"], ap["replicated"]["n"], pct(ap["replicated"]["wilson95"]), ap["partial"]["n"], pct(ap["partial"]["wilson95"]),
                 ap["could-not-run"]["n"], pct(ap["could-not-run"]["wilson95"])),
             "- No package matched the paper's own numbers (the paper-table threshold). Every replicated or partial call is against the shipped outputs.",
             "- Lean v2 pooled (%d claims): proved %d, disproved %d, could-not-prove %d, could-not-state %d; faithful statements %d (%s)." % (
                 lp["claims_scored"], lp["outcomes"]["proved"]["n"], lp["outcomes"]["disproved"]["n"], lp["outcomes"]["could-not-prove"]["n"],
                 lp["outcomes"]["could-not-state"]["n"], lp["faithful_statements"]["n"], pct(lp["faithful_statements"]["wilson95"])), "",
             "## Lean track", ""] + lean_rows(L) + ["", "Lean funnel:", ""] + funnel_rows(L) + [
             "", "## Code track, headline: public-data subset", ""] + code_rows(C, "public_data_subset") + [
             "", "## Code track, all packages", ""] + code_rows(C, "all_packages") + [
             "", "## Code funnel", "", "'Partial' includes packages that ran but had no shipped outputs to compare (0 numbers compared).", ""] + fr + [
             "", "## Packages whose outcome differs between v1 and v2", ""] + ch + [
             "", "## Check of every 'replicated' and 'proved/disproved' claim", "",
             "False 'replicated' claims found: %s. Lean proved or disproved claims: %s." % (d["false_replicated_claims"] or "none", json.dumps(d["lean_verified_claims"]))] + sc + [
             "- Caveat on 23195869: the regenerated numbers come from an auxiliary literature-count script, not from the paper's main empirical tables (the shipped main-table files were not regenerated). The call is true as stated (all regenerated numbers match the shipped outputs) but it is not a replication of the paper's main results. It is also contaminated and outside the public-data subset, so the headline is unaffected.",
             "", "## Disclosures", "",
             "- **Harness timeouts:** %s. The external per-record limit (`ecc/ops/formal_record_limit.py`) killed no record in either code run. 22108378 completed normally under both v1 and v2 (partial). The original v2 batch-2 process was killed at about 15:27 GMT on 22 Nov (cause not logged); the wrapper then ran its 5 remaining records fresh, through the frozen entry point." % (
                 "none" if not any(C[k]["harness_timeout"] for k in C) else {k: C[k]["harness_timeout"] for k in C if C[k]["harness_timeout"]}),
             "- **20442708, ENOSPC (pending):** %s" % d["pending_infra"]["20442708"],
             "- **Other could-not-run records with resource errors in their logs** (counted as could-not-run under the frozen rule; possibly infrastructure; not rerun):"] + rf + [
             "  - Notes: 24113303: pip ran out of disk while installing torchvision (a required package, time_iteration, is also not on PyPI). 21522732: torch failed to allocate about 538 MB. 14792036 (v2): one of four R Markdown files crashed when a thread could not be created; it was partial under v1 (0 numbers compared), so this v1-to-v2 change is likely infrastructure, not method.",
             "- **Exclusions:** %d of 46 packages are outside the public-data subset under the README keyword rule (`v2/eligibility.py`, `ELIGIBILITY_22nov.json`; fixed at 14:13 GMT on 22 Nov, before tabulating by eligibility). Crude rule, not checked by a human." % C["v2_pooled"]["excluded_private_or_proprietary"],
             "- **Contamination:** the v2 overflow fix was prompted by a batch-1 v1 crash on 23195869. Rows 'without 23195869' drop it. Batch 2 is uncontaminated.",
             "- **Code v2 entry points chosen by the local model from the README:** %s." % ", ".join(str(i) for i in C["v2_pooled"]["llm_readme_entry"]),
             "- **Lean:** v2 runs the faithfulness gate before the prover, so its counts of proofs rejected as unfaithful are lower bounds. The two faithful v2 statements were not proved or disproved.",
             "- **Not done:** judge calibration on dev with planted mutants; dev rerun under the exact frozen v2 settings."]
    print("\n".join(lines))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
