# Kanchay v5 plan (13 Dec 2026, written before any v5 code exists and before any b6b package is listed)

Status: DESIGN. Nothing here is frozen until the EG verdicts below are GO and dev validation passes.

## Why v5
Held-out 40 after v4i5b (sensitivity analysis, now SEEN data, never used for tuning again): 17/40 produce results, 0 confirmed full,
14 partial (10 of them ship no outputs, so nothing to compare), 23 could-not-run (12 engineering, 8 compute, 3 data not shipped).
The two big levers are (A) a comparator for packages without shipped outputs and (B) a repair step for engineering failures.

## Bar to beat (public numbers, checked 13 Dec 2026)
- CORE-Bench Hard (45 curated CodeOcean capsules, agent answers questions about outputs): best 77.8% auto-graded, 95.5% after
  manual grading fixes (Opus 4.5 + Claude Code); HAL declared it solved. Next best 62.2% (Sonnet 4.5 + Claude Code).
- PaperBench (20 ICML papers, rebuild from scratch, LLM-judged rubric): best agent 21.0% (Claude 3.5 Sonnet); ML PhD best-of-3 41.4%.
- REPRO-Bench (112 social-science papers, judge reproducibility): best off-the-shelf agent 21.4%; REPRO-Agent about +71% relative.
- Kohler et al., EMNLP 2026: 48 social-science papers, reimplementation from methods text; cell-level comparison.
Kanchay differs: raw journal deposits (no curation that they already run), free local model only, deterministic number-level
comparison with a chance baseline, fresh pre-registered held-out batches. A headline must say this; we do not claim a CORE-Bench
number we did not measure. Phase D (later, separate review) runs Kanchay on the public CORE-Bench Hard test set for a like-for-like number.

## Component A: paper-table verification (comparator)
- Paper text: open-access PDF found blind from title/DOI before any run (v4i2/paper_fetch.py rules, title ratio >= 0.9), converted
  with pdftotext -layout. Targets: decimals with >= 3 significant digits on table rows inside table blocks (a "Table N" caption
  up to the next caption/section), frozen and hashed per package BEFORE the run. The runner and the repair agent never see them.
- Match: a target counts when a regenerated token (new/modified text outputs + run stdout/stderr) equals it as printed or after
  rounding to its printed decimals. Chance: decoys (value moved 5-30%, same precision, 20 draws); binomial tail p.
- Labels (pre-registered; shipped-output comparison keeps priority when it exists):
  - paper-full: no failed run, targets >= 30, coverage >= 0.80, p < 1e-6, coverage - chance >= 0.5.
  - paper-partial: coverage >= 0.30 and p < 1e-6.
  - otherwise no paper evidence (label falls back to the v4i5b rule).
  - replicated = shipped reproduced with 0 mismatches and no failed run, OR (no shipped outputs and paper-full).
  Every replicated label is nominated for a blind hand check; the headline reports both auto and hand-checked counts.
- Controls: cross-package negative sweep (package X tokens vs package Y targets) must give 0 paper-full and 0 paper-partial;
  dev packages only for threshold sanity. Thresholds are written here before computing anything on dev.

## Component B: sandboxed repair agent (Qwen 3.8 27B first)
- Runs only after the deterministic v4i5b run (kept unchanged as the ablation baseline) has failed runs.
- Input to the model: failing command, last 3 KB of its error output, package file list (names only), README (first 8 KB),
  R/Python versions, deposit date. Never: shipped output contents, paper text, targets, scores.
- Output: JSON actions from a closed whitelist, each validated and logged:
  install_r (CRAN/PPM date-capped, CRAN Archive, GitHub owner/repo@ref named in package files, R-universe, r-inla repo),
  install_py (PyPI, deposit-date cap first), apt (Debian package names), mkdir (relative, inside package),
  alias (symlink a missing path to an existing package file with the SAME basename), run_plan (order/cwd/args of scripts
  that exist in the package; args only if the README states them), prelude_assign (string variable = existing package path).
  No edits to package source, no network in the run itself (installs happen outside the run sandbox, as now).
- Caps: 3 repair rounds, 6 actions per round, 90 min wall per package beyond the baseline run, at most 4 Qwen 3.8 27B calls
  in flight across lanes. Fallback models: free models; Haiku only as last resort, logged to the ledger.
- Reported as two arms on the same batch: deterministic-only and deterministic+repair. Headline uses the pre-registered arm
  (deterministic+repair) and always shows the ablation.

## Component C: widened fresh held-out batch b6b
- b6 found 0 eligible: the five Zenodo journal communities are exhausted (all records screened in earlier batches; only
  2 new passes, both excluded by the README omit-wording rule).
- b6b source: Zenodo records with title containing "replication package" / "replication files" / "replication code"
  (newest first), open access, with a related identifier (isSupplementTo / isSupplementedBy / references) to a journal
  or working-paper DOI. Same language screen (R and/or Python; no Stata/Matlab/Julia/Fortran/GAMS/SAS/Dynare), size <= 300 MB,
  not in any earlier id set (dev, dev2, dev3, b1-b6, es leftovers). Eligibility from metadata/README only (b5 logic unchanged).
- Target 25 eligible (eligibility_b5 cap), in screening order. Paper PDFs fetched blind with the Component A rule before any run;
  packages without an open-access paper stay in the batch (shipped-output comparison only) and are reported as a stratum.
- Nothing inside b6b packages is opened until v5 is frozen and hashed.

## Validation on development packages only
1. Network Goods 21419250 stays 492/492, replicated.
2. Component A on dev packages with paper text: report coverage/chance; negative sweep 0 passes.
3. Component B on the 7 dev packages that are could-not-run under v4i5b (13732512, 14968870, 16895137, 19568729, 19614763,
   19866751, 20801242): count recovered runs, list every action; no regression on 21419250 and 15044955.
4. Freeze v5 (hash all v5 files + b6b manifest) only after 1-3; then launch b6b in 4 lanes.

## Not allowed
Tuning on the 40 held-out packages; showing expected numbers to any model; pooling v5 results with older batches.

## EG round 1 (13 Dec 2026 ~04:05-04:20 London time): adopted before any v5 run, b6b listing or code freeze
Reviewers: Qwen 3.8 27B GO WITH CONDITIONS (lean_eval/eg/rv5plan_qwen.txt); Nemotron 3.5 Super (free) GO WITH CONDITIONS (rv5_free.txt).
Adopted:
1. b6b screen and eligibility rule pre-registered in sets/b6b_rule.json; full screening log with every rejection reason committed.
   Eligibility uses b5/eligibility_b5.py unchanged, which stops at 25 eligible (target is 25, not 30).
2. Component A: the paper p-value threshold is Bonferroni-corrected for the batch: p < 1e-6 / N_packages; target counts and
   chance rates are reported per package.
3. Component B: the alias (symlink) action is removed. GitHub installs only at a ref named in the package files, else the last
   commit on or before the deposit date (pinned SHA logged).
4. Negative sweep over all ordered pairs of packages with targets (dev now; b6b after its run, regenerated tokens of X vs targets
   of Y); the observed false-positive rate is reported, and any paper-verified label in b6b counts only if that sweep has 0 passes.
5. Labels: "replicated" stays shipped-output reproduction with 0 mismatches and no failed run. A package with no shipped outputs
   that meets paper-full is labelled "paper-verified", reported separately; headline shows both, never merged silently.
6. The v4i5b baseline (frozen 64c30e37095c) is the deterministic arm; deterministic-only and deterministic+repair are shown side by side.
7. Component B whitelist, caps and model are fixed now; the 7 dev could-not-run packages are smoke tests only, not tuning targets.
8. No headline comparison to CORE-Bench / PaperBench / REPRO-Bench until Phase D measures a like-for-like number; differences stated.
9. (Qwen) all v5 files and the b6b manifest hashed before launch; no regression on 21419250 and 15044955.
