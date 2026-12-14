# Kanchay v5.1 addendum (13 Dec 2026 ~05:00 London time; written before any v5.1 code change and before any b6c record is listed)

Base: v5/PLAN_V5.md with all EG round 1-2 conditions. b6b (25 packages, 1/25 open-access papers) is archived untouched: never run, never scored.
Trigger: v5 dev smoke recovered 0/6 could-not-run dev packages; the causes were plumbing gaps in the repair loop (DEV_VALIDATION.md).

## Four general repair-agent fixes (no package-specific rule)
F1 run_plan path handling: a step's script is a path relative to the package root (validator rejects absolute paths, "..", and
   anything outside the package). The runner invokes the script by its absolute staged path when the step sets
   "invoke": "absolute" (scripts that locate themselves from --file / __file__), else by the default relative path.
F2 install feedback: every install action that fails (rc != 0, or the package still cannot load) is fed back to the next round
   (command, rc, last 300 chars of its output) as a failed action, so the model can pick another allowed repository or fix.
F3 run_plan completeness: a run_plan must contain every script the default plan ran (reorder, cwd and README-stated args are
   allowed; adding package scripts is allowed). A plan that drops a default script is rejected and the rejection (with the list
   of missing scripts) is fed back.
F4 model retry: when a reply is empty or has no parseable JSON, the same prompt is retried once (same model order); then the round
   ends with no action.
Unchanged: whitelist types, caps (3 rounds, 6 actions/round, 90 min extra wall), Qwen 3.8 27B first, no source edits, no shipped
outputs/paper/targets shown to the model, deterministic arm unchanged (v4i5b).

## Dev validation (development packages only)
Targets: 19866751, 19614763, 19568729 (the three where the smoke showed a plumbing gap) plus regression on 21419250 (must stay
492/492). Rule fixed now: launch only if at least 2 of the 3 recover cleanly (repair arm: no failed run, verdict not
could-not-run) and 21419250 does not regress. Otherwise stop and report.

## Fresh held-out batch b6c (open-access paper stratum, so Component A gets a real out-of-sample test)
Screen (v5/screen_b6c.py): Zenodo records with title "replication package" / "replication files" / "replication code",
publication date 2019-01-01 to 2024-12-31 (older deposits whose papers are indexed), newest first, open access, a DOI relation
to a paper, R and/or Python only (no Stata/Matlab/Julia/Fortran/GAMS/SAS/Dynare), <= 300 MB, id not in any earlier set
(dev, dev2, dev3, b1-b6, and every b6b screen pass).
Paper gate (metadata only, BEFORE any package file is downloaded or opened): v4i2/paper_fetch.py rules (DOI relation ->
Unpaywall / OpenAlex / arXiv / Semantic Scholar; title match >= 0.9 with the cleaned title); keep only records with an
open-access PDF from which v5/paper_table_v5.py extracts >= 10 table targets. Targets are frozen at this point.
Eligibility: b5/eligibility_b5.py unchanged (README/metadata rules) on the paper-gated passes, in screening order, cap 25.
Scoring: the v5 rules (Bonferroni p < 1e-6 / N; replicated = shipped match; paper-verified separate; all-pairs negative
sweep on b6c must show 0 false labels before any paper-verified label counts). Both arms (deterministic, deterministic+repair).
Disclosed: b6c is selected on having an open-access paper, so it is a paper-available stratum, not a random sample of deposits.

## EG review of v5.1 (13 Dec ~05:05 London time): adopted before any v5.1 code change and before any b6c listing
Qwen 3.8 27B: GO (rv5_1_qwen.txt). Nemotron 3.5 Super (free): GO WITH CONDITIONS (rv5_1_free.txt). Adopted:
1. screen_b6c.py, gate_b6c.py, paper_fetch.py and paper_table_v5.py are hashed (v5/PRESCREEN_B6C_HASHES.json) and committed before any b6c record is listed; no later change.
2. The 2-of-3 dev rule is a binary launch gate only; the four fixes and prompt text are fixed before the dev rerun and not changed after seeing it.
3. All b6c reporting states it covers only open-access-paper, title-discoverable R/Python packages (a paper-available stratum).
4. The all-pairs negative sweep runs on the deterministic arm first; its code and zero-false-label result are archived before any repair-arm paper-verified label counts.
5. F3 tightened: run_plan may only reorder / set cwd / set README-stated args for the default scripts; adding scripts is not allowed (removes the wrapper/duplicate risk).

## Amendment A1 (13 Dec ~05:15 London time; after listing screen rows only, before any paper gate, eligibility check, download or run)
Observed yield (metadata counts only): of the first ~450 listed records, 369 lack a DOI relation to a paper; only 3 passed.
The DOI-relation filter is dropped from the screen: the paper gate already requires an open-access PDF whose title matches the
cleaned package title (>= 0.9), via OpenAlex/arXiv/Semantic Scholar title search or a DOI relation when present. Records that
were rejected only for "no-paper-doi" are language/size screened by the same rule. Everything else unchanged. Disclosed in reports.

## Amendment F1b (13 Dec ~05:25 London time; after the first v5.1 dev rerun of 19866751)
Observed: the planner copied absolute work-directory paths from the command list it was shown (e.g. /work/.../work_<id>/pkg/scripts/x.R), so the F1 validator rejected its run_plan three times despite the feedback.
Change (general, all packages): (a) commands and error tails shown to the planner have the run's work-directory prefix replaced by "<pkg>/", so paths are package-relative; (b) a run_plan script or cwd that is an absolute path inside the run's own work directory is normalized to the package-relative path before validation (anything else absolute stays rejected).
This is disclosed as a change made after a dev observation; dev packages remain smoke tests; the launch gate (2 of 3) is unchanged.
