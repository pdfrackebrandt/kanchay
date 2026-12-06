"""INTERIM scoring of finished held-out outputs (never touches running jobs). Usage: interim.py > OUT.json"""
import collections, glob, json, os, sys
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from summarize import wilson, cluster_ci

R = os.path.join(HERE, "results")
S = os.path.join(HERE, "sets")
LEAN_OUT = ("proved", "disproved", "could-not-prove", "could-not-state")
CODE_OUT = ("replicated", "partial", "failed", "could-not-run")
CONTAMINATED = {23195869}


def lean_recs(set_file, out_dir, rerun_dir=None):
    papers = json.load(open(os.path.join(S, set_file)))["papers"]
    rerun = {}
    if rerun_dir and os.path.isdir(os.path.join(R, rerun_dir)):
        for f in glob.glob(os.path.join(R, rerun_dir, "*.json")):
            for c in json.load(open(f))["claims"]:
                rerun[(c["arxiv"], c["label"])] = c
    recs, done, pending, n_set, n_done_set = [], [], [], 0, 0
    for p in papers:
        n_set += len(p["claims"])
        f = os.path.join(R, out_dir, "%s.json" % p["arxiv"])
        if not os.path.exists(f):
            pending.append(p["arxiv"])
            continue
        done.append(p["arxiv"])
        n_done_set += len(p["claims"])
        for c in json.load(open(f))["claims"]:
            k = (c["arxiv"], c["label"])
            if k in rerun and "pipeline error" in c.get("reason", ""):
                c = dict(rerun[k], infra_rerun=True)
            recs.append(c)
    return recs, done, pending, n_set, n_done_set


def lean_table(recs, done, pending, n_set, n_done_set):
    n = len(recs)
    cnt = collections.Counter(r["outcome"] for r in recs)
    groups = collections.defaultdict(list)
    for r in recs:
        groups[r["arxiv"]].append(r)
    elab = [r for r in recs if (r.get("statement_step") or {}).get("ok")]
    vac = [r for r in elab if r.get("vacuity")]
    faithful = [r for r in elab if (r.get("faithfulness") or {}).get("faithful")]
    reasons = collections.Counter()
    for r in recs:
        if r["outcome"] == "could-not-state":
            w = r.get("reason", "")
            reasons["declined by model" if "model:" in w else "did not elaborate" if "elaborate" in w else
                    "vacuous" if "vacuous" in w else "judged unfaithful" if "unfaithful" in w else "pipeline error" if "pipeline error" in w else w[:50]] += 1
    return {"papers_scored": len(done), "papers_pending": pending, "claims_scored": n, "claims_in_scored_papers": n_done_set, "claims_in_set": n_set,
            "coverage_attempted_of_scored": "%d/%d" % (n, n_done_set),
            "outcomes": {k: {"n": cnt.get(k, 0), "wilson95": wilson(cnt.get(k, 0), n), "paper_cluster95": cluster_ci(groups, k)} for k in LEAN_OUT},
            "faithful_statements": {"n": len(faithful), "of_claims": n, "wilson95": wilson(len(faithful), n)},
            "funnel": {"claims": n, "statement_elaborated": len(elab), "vacuous": len(vac), "judged_unfaithful": len(elab) - len(vac) - len(faithful), "faithful": len(faithful)},
            "proofs_rejected_unfaithful": sum(1 for r in recs if r.get("rejected_unfaithful_proof")),
            "disproofs_rejected_unfaithful": sum(1 for r in recs if r.get("rejected_unfaithful_disproof")),
            "could_not_state_reasons": dict(reasons), "infra_reruns": sum(1 for r in recs if r.get("infra_rerun"))}


def code_recs(manifest, out_dir, rerun_dir=None):
    ids = [r["id"] for r in json.load(open(os.path.join(S, manifest)))["records"]]
    recs, pending = [], []
    for i in ids:
        f = os.path.join(R, out_dir, "%d.json" % i)
        rf = os.path.join(R, rerun_dir, "%d.json" % i) if rerun_dir else ""
        if rf and os.path.exists(rf):
            r = dict(json.load(open(rf)), infra_rerun=True)
        elif os.path.exists(f):
            r = json.load(open(f))
        else:
            pending.append(i)
            continue
        cc = os.path.join(R, out_dir, "%d.code_check.json" % i)
        r["entry_rule"] = json.load(open(cc)).get("entry_rule") if os.path.exists(cc) else None
        recs.append(r)
    return recs, pending


def code_table(recs, pending, elig, exclude=()):
    def tab(rs):
        n = len(rs)
        c = collections.Counter(r["outcome"] for r in rs)
        return {"n": n, "outcomes": {k: {"n": c.get(k, 0), "wilson95": wilson(c.get(k, 0), n)} for k in CODE_OUT},
                "matches_paper": sum(1 for r in rs if (r.get("evidence") or {}).get("matches_paper"))}
    rs = [r for r in recs if r["id"] not in exclude]
    pub = [r for r in rs if elig.get(r["id"], True)]
    cnr = collections.Counter((r.get("evidence") or {}).get("could_not_run_cause") for r in rs if r["outcome"] == "could-not-run")
    return {"all_packages": tab(rs), "public_data_subset": tab(pub), "excluded_private_or_proprietary": len(rs) - len(pub),
            "pending": pending, "could_not_run_causes": {str(k): v for k, v in cnr.items()},
            "llm_readme_entry": [r["id"] for r in rs if r.get("entry_rule") == "llm_readme"],
            "harness_timeout": [r["id"] for r in rs if (r.get("evidence") or {}).get("ops_harness_timeout")],
            "infra_reruns": [r["id"] for r in rs if r.get("infra_rerun")],
            "per_package": [{"id": r["id"], "outcome": r["outcome"], "public": elig.get(r["id"], True)} for r in rs]}


def main():
    elig = {p["id"]: p["eligible_public_data"] for p in json.load(open(os.path.join(R, "ELIGIBILITY_22nov.json")))["packages"]}
    out = {"label": "INTERIM", "lean": {}, "code": {}}
    L = {("v1", "b1"): lean_recs("lean_heldout.json", "lean_heldout_formal-v1", "lean_heldout_formal-v1_rerun"),
         ("v2", "b1"): lean_recs("lean_heldout.json", "lean_heldout_formal-v2"),
         ("v2", "b2"): lean_recs("lean_heldout_b2.json", "lean_heldout_b2_formal-v2")}
    for (v, b), x in L.items():
        out["lean"]["%s_%s" % (v, b)] = lean_table(*x)
    a, b = L[("v2", "b1")], L[("v2", "b2")]
    out["lean"]["v2_pooled"] = lean_table(a[0] + b[0], a[1] + b[1], a[2] + b[2], a[3] + b[3], a[4] + b[4])
    C = {("v1", "b1"): code_recs("code_heldout.json", "code_heldout_code-v1"),
         ("v2", "b1"): code_recs("code_heldout.json", "code_heldout_code-v2", "code_heldout_code-v2_rerun"),
         ("v1", "b2"): code_recs("code_heldout_b2.json", "code_heldout_b2_code-v1"),
         ("v2", "b2"): code_recs("code_heldout_b2.json", "code_heldout_b2_code-v2")}
    for (v, bb), (rs, pend) in C.items():
        out["code"]["%s_%s" % (v, bb)] = code_table(rs, pend, elig)
    out["code"]["v2_b1_without_contaminated"] = code_table(*C[("v2", "b1")], elig, CONTAMINATED)
    for v in ("v1", "v2"):
        rs = C[(v, "b1")][0] + C[(v, "b2")][0]
        pend = C[(v, "b1")][1] + C[(v, "b2")][1]
        out["code"]["%s_pooled" % v] = code_table(rs, pend, elig)
        out["code"]["%s_pooled_without_contaminated" % v] = code_table(rs, pend, elig, CONTAMINATED)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
