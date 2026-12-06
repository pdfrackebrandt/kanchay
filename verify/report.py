"""Assemble report.json + report.md from math.json and code.json."""
import json, os, sys, hashlib, datetime
outdir, pdf = sys.argv[1], sys.argv[2]
m = json.load(open(f"{outdir}/math.json")) if os.path.exists(f"{outdir}/math.json") else None
c = json.load(open(f"{outdir}/code.json")) if os.path.exists(f"{outdir}/code.json") else None
st = json.load(open(f"{outdir}/stats.json")) if os.path.exists(f"{outdir}/stats.json") else None
if st is None and os.path.exists(f"{outdir}/paper.txt"):
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import stats as _stats
    st = _stats.run(open(f"{outdir}/paper.txt", errors="ignore").read())
    json.dump(st, open(f"{outdir}/stats.json", "w"), indent=1)
sha = hashlib.sha256(open(pdf, "rb").read()).hexdigest()
rep = {"paper_pdf": os.path.basename(pdf), "pdf_sha256": sha, "run_date": datetime.date.today().isoformat(),
       "math": m, "code": c, "stats": st,
       "summary": {"math": {s: sum(1 for x in (m or {}).get("statements", []) if x["status"] == s)
                            for s in ("verified", "not-falsified", "failed", "conflict", "unproven", "not-formalisable")},
                   "code": (c or {}).get("verdict", "not-run")}}
json.dump(rep, open(f"{outdir}/report.json", "w"), indent=1)
L = [f"# Verification report: {os.path.basename(pdf)}", "", f"PDF SHA-256 `{sha[:16]}…`, run {rep['run_date']}.", "",
     "Verdicts are mechanical checks, not judgements of the ideas. Humans judge the ideas.", "",
     "## A. Math check", ""]
if m:
    L += [f"Model: `{m['model']}` (free, blinded prompts). Statements found: {m['n_statements']}. "
          f"Summary: {rep['summary']['math']}.", "", "| Statement | sympy | Lean | Overall |", "|---|---|---|---|"]
    for s in m["statements"]:
        L.append(f"| {s['label']} | {s['sympy']['status']} | {s.get('lean', {}).get('status', '-')} | **{s['status']}** |")
    for s in m["statements"]:
        if "lean" in s and s["lean"].get("lean"):
            L += ["", f"### {s['label']}: Lean attempt ({s['lean']['status']})", "", "```lean", s["lean"]["lean"].strip(), "```"]
            if s["lean"].get("note"): L.append(f"_{s['lean']['note']}_")
    L += ["", "Status key: verified = sympy simplification or compiled Lean proof; not-falsified = no counterexample in random "
          "sampling (not a proof); failed = a counterexample was found; unproven = no proof compiled (not evidence of an error); conflict = one checker verified and another found a counterexample; not-formalisable = no explicit claim the "
          "tools can state. A Lean 'verified' only proves the statement the model wrote; check it matches the paper."]
else:
    L.append("Not run.")
L += ["", "## B. Code check", ""]
if c:
    L += [f"**Verdict: {c['verdict']}**" + (f" ({c.get('why')})" if c.get("why") else ""), "",
          f"Languages: {c['languages']}. Entry: {c['entry']}. Wall time: {c['wall_seconds']} s. "
          f"README mentions restricted data: {c['readme_mentions_restricted_data']}.", ""]
    if c.get("tier"):
        L.append(f"Tier: {c['tier']}.")
    meta = c.get("metamorphic") or {}
    looks = []
    for te in meta.get("tests") or []:
        if te.get("violations") and not te.get("information"):
            looks.append(f"- {te.get('name')}: needs a human look" + (f" ({te.get('why')})" if te.get("why") else ""))
    if looks:
        L += ["", "Invariant checks (needs a human look, not an error finding):"] + looks + [""]
    elif meta.get("status") and meta.get("status") != "passed":
        L += [f"Invariant checks: {meta.get('status')}" + (f" ({meta.get('why')})" if meta.get("why") else "") + ".", ""]
    sr = c.get("sample_restrictions") or {}
    if sr.get("columns"):
        L += ["Sample restrictions (information only, not a finding): " + ", ".join(map(str, sr["columns"])) + ".", ""]
    if c.get("files"):
        L += [f"Numbers compared with the authors' shipped outputs: {c['numbers_compared']}, mismatches: {c['mismatches']}"
              + (f" (match share {c['match_share']})" if "match_share" in c else "") + ".", "",
              "| Output | numbers (shipped / rerun) | mismatches | decimals found in paper PDF |", "|---|---|---|---|"]
        for f in c["files"]:
            L.append(f"| {f['file']} | {f['n_orig']} / {f['n_rerun']} | {f['n_mismatch']} | {f.get('decimals_found_in_paper', '-')} of {f.get('decimals_in_output', '-')} |")
        bad = [f for f in c["files"] if f.get("first_mismatches")]
        if bad:
            L += ["", "First mismatches (index, shipped, rerun):"] + [f"- {f['file']}: {f['first_mismatches'][:5]}" for f in bad[:10]]
    for r in c.get("runs", []):
        if r.get("rc") != 0 or r.get("error_cells"):
            L += ["", f"Run problem: `{r['cmd'][-120:]}` rc={r['rc']} error_cells={r.get('error_cells', 0)}"]
    L += ["", "Verdict key: reproduced = every regenerated number equals the shipped output (rtol 1e-6) and all runs "
          "succeeded; partial = >= 90% match or some runs failed; failed = < 90% match; not-runnable = proprietary "
          "software, missing data or no entry point. 'Decimals found in paper PDF' is a supporting check that the "
          "shipped outputs are the numbers printed in the paper."]
else:
    L.append("No code/data supplied.")
r = json.load(open(f"{outdir}/referee.json")) if os.path.exists(f"{outdir}/referee.json") else None
rep["referee"] = r; json.dump(rep, open(f"{outdir}/report.json", "w"), indent=1)
L += ["", "## C. AI referee (blinded, free models; predictions, not verdicts)", ""]
if r:
    ks = list(r["questions"])
    L += ["| Referee | importance | novelty | method fit | " + " | ".join(ks) + " |", "|---" * (4 + len(ks)) + "|"]
    for x in r["referees"]:
        c = x["calls"] or {}
        L.append(f"| {x['referee']} | {c.get('importance')} | {c.get('novelty')} | {c.get('method_fit')} | "
                 + " | ".join(str(c.get(k)) for k in ks) + " |")
    L.append("| **mean** | | | | " + " | ".join(str(r["mean"][k]) for k in ks) + " |")
    for x in r["referees"]:
        c = x["calls"] or {}
        if c.get("key_risks"): L.append(f"- {x['referee']} key risks: " + "; ".join(c["key_risks"]))
    L += ["", "Questions: " + " ".join(f"`{k}`: {v}" for k, v in r["questions"].items()),
          "", "Each call is in `verify/ledger.jsonl` with a UTC timestamp and SHA-256 hashes; scored later with "
          "`verify/score.py` (Brier score, see docs/REPRO_PLAN.md). Unparseable answers are recorded as null."]
else:
    L.append("Not run.")
L += ["", "## D. Reported statistics (mechanical check)", ""]
if st:
    L += [f"**Status: {st.get('status')}.** " + (st.get("evidence") or ""), ""]
    looks = []
    for it in st.get("items") or []:
        if it.get("status") == "fail":
            looks.append("- " + (it.get("kind") or "check") + ": needs a human look" + (f" ({it.get('why')})" if it.get("why") else ""))
    if looks:
        L += ["Inconsistencies (needs a human look, not an error finding):"] + looks + [""]
    g = st.get("guard") or {}
    if g.get("integrity_flag") or g.get("flags"):
        L += ["Authenticity scan (needs a human look, not a finding): " +
              (", ".join(f"{k}={v}" for k, v in (g.get("counts") or {}).items()) or "flags present") + ".", ""]
    if "Known false alarms" in (st.get("evidence") or ""):
        pass
    elif any((it.get("kind") == "stars") for it in (st.get("items") or [])):
        L.append("Known false alarms: one sided tests, non standard star thresholds, t values printed in brackets, clustered errors where the degrees of freedom are clusters minus 1.")
else:
    L.append("Not run.")
L += [""]
open(f"{outdir}/report.md", "w").write("\n".join(L) + "\n")
print(f"{outdir}/report.md")
