# Held-out evaluation protocol (frozen before any held-out scoring run)

Two tracks. Each has a held-out set chosen by a mechanical rule, a separate dev set, and a fixed pipeline version. The held-out sets are never used for tuning. Each pipeline version runs once on the held-out sets, and its raw outputs go into a new directory, `verify/formal/results/<set>_<version>/`.

## Lean track

- **Held-out papers:** arXiv papers with primary category econ.TH, submitted 1 to 31 Oct 2026, taken in submission order. A paper is kept if its LaTeX source has at least one theorem-like environment. The first 12 kept papers form the set. Claims are the first 5 theorem-like environments in document order (theorem, proposition, lemma, corollary, claim, fact, observation, result), extracted deterministically by `tex_claims.py`. The set has 12 papers and 54 claims.
- **Dev papers:** the same rule for 1 to 15 Sep 2026, first 5 kept. The set has 5 papers and 25 claims.
- **Pipeline (`formalize.py`):**
  - The formalizer gets up to 3 attempts, with Lean elaboration errors fed back. Only `import Mathlib` is allowed as an import. Complete definitions and instances are allowed. Not allowed: notation, axiom, opaque, macro, syntax, sorry, extra imports, and set_option except maxHeartbeats/maxRecDepth. Soundness does not rest on this list: every accepted proof must pass `#print axioms` with only the three standard axioms.
  - Deterministic vacuity gate, using the fixed tactic portfolio plus `simp_all` over the locally introduced definitions. A statement is rejected if:
    - its conclusion is `True`;
    - `False` follows from its hypotheses;
    - or its conclusion follows with every named hypothesis dropped, which marks a trivial formalization of a conditional claim.
  - Proof: a fixed tactic portfolio, then up to 4 model attempts with compiler feedback.
  - If no proof compiles, a disproof attempt: the negation `¬ ∀ binders, conclusion`, by portfolio then 2 model attempts.
  - Kernel gate: no sorry; only `propext`, `Classical.choice` and `Quot.sound` axioms; the statement is assembled by the pipeline, never by the prover.
  - Faithfulness gate on every statement that elaborates:
    - A back-translator, which never sees the paper, renders the comment-stripped Lean in English.
    - Judge A compares that English with the paper's claim and context.
    - Judge B compares the Lean directly with the claim.
    - Faithful only if both say FAITHFUL.
    - The back-translator and both judges are three different free models, none the formalizer's.
- **Outcome per claim:**
  - **proved:** a proof compiled and the statement is faithful.
  - **disproved:** a proof of the negation compiled and the statement is faithful.
  - **could-not-prove:** the statement is faithful but neither compiled.
  - **could-not-state:** no statement elaborated, the model declined, or the statement was vacuous or judged unfaithful.
  - The faithfulness gate always judges the formalized claim itself, never its negation. A disproof is the kernel-checked negation of a statement that was judged faithful.
  - The report also counts proofs and disproofs that compiled but were rejected as unfaithful.
- **Judge calibration (dev only):** dev statements that elaborate get deterministic planted mutants of five kinds:
  - the conclusion negated;
  - the first top-level conjunct kept and the others dropped;
  - the first inequality's strictness flipped;
  - the first numeric constant in the conclusion raised by 1;
  - the last named hypothesis dropped.
  
  The report gives the share of mutants the gate still accepts, with its interval. That share is the gate's false-faithful rate on known-unfaithful statements. Next to the raw proved and disproved counts, the report gives each count × (1 − upper bound of the false-faithful rate). That figure is an estimate that holds only if real unfaithful statements are no harder to detect than the mutants. It is not a guaranteed lower bound.
- **Definitions:** the back-translator and both judges are told to unfold every definition, instance and notation that the formalizer introduced. A degenerate or answer-hard-coding definition is a DIVERGE.
- **Pinned model rosters**, disjoint across the faithfulness roles (the formalizer and prover are the same model by design). No model serves as both back-translator and judge, and the model that answered is logged for every call.
  - Formalizer and prover: the frozen local Qwen-family 27B model, at temperature 0 on the first try and 0.6 on retries.
  - Back-translator: `baidu/ernie-5.5-flash-preview:free`, falling back to `deepseek-v4.1-flash-free`.
  - Judge A (back-translation): `nvidia/nemotron-3.5-super-vl:free`, falling back to `google/gemma-4-31b-it:free`.
  - Judge B (direct, the harder check, given the largest model): `nvidia/nemotron-3-ultra-550b-a55b:free`, falling back to `longcat-2.5-free`.
  - For OpenRouter calls, the model ID the API reports as served must match the requested ID. A mismatch counts as a failed call.
  - All judges run at temperature 0.
  - The report counts the claims that a fallback model answered.
  A claim whose judges are all unavailable is counted could-not-state, not passed.

## Code track

- **Held-out packages:** Zenodo community `restud-replication` in API `sort=newest` order. Excluded are the 5 records used before (dev) and records over 300 MB. The zip contents are listed with HTTP range requests. A package passes if it has at least 1 R or Python file and no Stata, MATLAB, Julia, Fortran, GAMS, SAS or Dynare file. The first 12 passing records form the set. The set is not screened for data availability or run time.
- **Dev packages:** passing records 13 to 16, plus Network Goods (Zenodo 21419250).
- **Matching rule:** a regenerated number matches a shipped one within rtol 1e-6. A decimal "appears in the paper" when the same printed token, with 3 or more significant digits, is in the `pdftotext` output. The chance rate comes from decoys at the same printed precision, and the binomial tail gives p.
- **Paper text:** an open-access PDF found through OpenAlex by exact title match (similarity 0.9 or higher). If there is none, the comparison uses shipped outputs only.
- **Pipeline (`code_eval.py`, which wraps `verify/code_check.py`):**
  - The package runs in the bubblewrap sandbox with no network.
  - CRAN and PyPI dependencies are pre-installed.
  - Every regenerated number is diffed against the shipped outputs at rtol 1e-6.
  - Decimals are matched against the paper text and tested against a decoy chance rate.
  - Mismatches trigger a second hash seed, to catch numbers that vary from run to run.
  - Each command times out after 3,600 s. BLAS, OpenMP and NumExpr are limited to one thread.
- **Outcome per paper:**
  - **replicated:** either all regenerated numbers match the shipped outputs (at least 1 compared, no failed run, no run errors), or, when there are no shipped outputs, at least 10 regenerated decimals appear in the paper, making up at least 80% of them, with chance p below 0.001 and no failed run.
  - **failed:** mismatches against the shipped outputs, with match share under 0.9.
  - **partial:** the package ran, but replication could not be confirmed. This covers some mismatches, some failed runs, or too few numbers found in the paper.
  - **could-not-run:** no entry point, an unsupported language, or every run failed with nothing comparable. The cause is split into timeout, missing data, crash, or no entry point.

- **Reported separately:** whether the shipped outputs match, and whether the paper text matches (`matches_paper`). Replicated against shipped outputs alone means computationally reproducible; it does not mean the paper's printed tables were checked.

## Freezing and reporting

- Before the first held-out run, the exact arXiv IDs with source hashes, the Zenodo record IDs with file hashes, the paper-PDF hashes and the pipeline file hashes are committed in `heldout_manifest.json`.
- Every rate is reported with its count, over all claims or all papers in the set, with a Wilson 95% interval. Lean rates also get a paper-level cluster-bootstrap interval (2,000 resamples, seed 20261001), because claims within a paper are not independent.
- Known limits:
  - Dependencies are installed at current versions; the authors' versions are not pinned.
  - Decimals found in the paper are counted as tokens, not as distinct values. The 3-significant-digit floor removes the commonest low-complexity tokens.
  - No human audit of the faithfulness verdicts.
  - Run-to-run variance of the free models is not in the intervals, because the held-out set gets one run per version.
  - On OpenCode Zen fallbacks, the served-model identity is only the requested ID.
  - Hard-coded definitions are caught by the judges and the unfolding gates, not by a mechanical opaque-placeholder test.
  - `pdftotext` output is not normalized.
  - No false-rejection (faithful-statement) control.

## Versions

| Version | Change | Tuned on |
|---|---|---|
| formal-v1 / code-v1 | First frozen pipeline | none |
| formal-v2 / code-v2 | Lean: 5 statement attempts (temperature 0.7 on retries), syntax guide, placeholder rejection, vacuity feedback inside the statement step, faithfulness gate before the prover (gate-rejected statements get a 1-attempt proof probe), local-model wait 300 s, remote socket wait 300 s, prover output 2000 tokens. Code: R compatibility profile (author paths in source/setwd, install.packages no-op, IDE context), vector-listed packages pre-installed, overflow-safe tolerance, README-guided entry point via the local model (reported as stratum `llm_readme`), symlink zip entries extracted as plain files (stratum `symlink`). Dev result: no outcome gain over v1; more statements elaborate (18 vs 11 of 25). The two runtime caps were added after the dev run. | dev (5 Lean papers, 5 code packages) |

Held-out batch 2 (frozen in `FROZEN_B2_SETS_HASHES.json` before any scoring): 30 Lean papers / 141 claims and 34 code packages, disjoint from batch 1 and dev. Rates are reported per batch and pooled. The local model is called Qwen 3.8 27B in reports.


## Addendum: code-v4infra (23 Nov 2026, written before any v4infra run)

Purpose: a disclosed rerun of the 29 held-out public-data code packages (batches 1+2) after infrastructure fixes. The frozen
v2 held-out result (`results/HELDOUT_V2_FINAL_22nov.*`) stays exactly as it is; v4infra is reported next to it, labelled
"rerun after infrastructure fixes", and is NOT a clean held-out estimate: the environment fixes E1-E10 were chosen from the
error classes in the v2 held-out logs (never from comparing outputs, and no fix is specific to one package).

- Runner: `code_eval_v4i.py` = the dev-built code-v4 runner (v2 + v3 + v4 wrappers, built on dev packages only) plus
  environment fixes E1-E10 listed in its docstring (python/pip shims, toolchain PATH with pandoc 3, 12 GB address space plus
  3 GB box swap, thread budget +4000, 7200 s per command, longer install timeouts, Julia 1.10 + IJulia with julia-1.x kernels,
  exact requirements.txt pins in a per-package dir, extra LaTeX packages, Python read-path suffix repair).
- Unchanged: scorer (`code_eval.outcome`), tolerances, thresholds, entry-point rules, `numdiff`, the package files (v4
  script-hash audit), no GitHub installs, no proprietary software, no package edits.
- Set: all 29 public-data packages under `v2/eligibility.py` (`ELIGIBILITY_22nov.json`), from the frozen manifests
  `sets/code_heldout.json` and `sets/code_heldout_b2.json`. Outputs only in NEW dirs `results/code_heldout_code-v4infra`
  and `results/code_heldout_b2_code-v4infra`.
- Scoring: replicated / partial / failed / could-not-run by the unchanged rule, Wilson 95% intervals, n = 29, and per-package
  before (v2) / after (v4infra) with the fix class that changed the outcome.
- Headline count: only true full replications, i.e. a 'replicated' (or matches-paper) result that a blind hand check confirms
  against the paper's own reported numbers (the regenerated numbers are found in the paper's tables at the printed precision;
  a match only against shipped outputs that are not the paper's results does not count). Partials are never counted as
  replications.
- Reported with it: resolved dependency versions for pins/Julia/error-driven installs, the resource envelope, that no
  runner-only vs environment-only ablation was run on held-out (only per-package attribution from the logs), and that these
  29 packages can no longer validate later changes (a fresh held-out set is needed, e.g. sets/code_heldout_b3.json).
- Freeze: `FROZEN_V4I_HASHES.json` (rewritten after the amendment) (runner, wrappers, shims, scorer, manifests, eligibility, tool versions) written and
  committed before scoring. EG review: `EG_LOG.md`, section code-v4infra.
- Amendment before scoring (23 Nov, about 09:45 GMT): attempt 1 (launched 09:29, stopped 09:36 GMT) is discarded and kept in
  `results/*_code-v4infra_attempt1` (4 records, all could-not-run). Harness bugs, not method: the pins, Julia depot and
  kernel dirs were created after the sandbox binds were computed (so the pins were invisible), and the E8 pin install of a
  pip-freeze dump with CUDA torch filled the disk (ENOSPC). Fixes: dirs created at import; E8 limited to pins of packages
  the scripts import whose installed version differs; torch-family pins from the PyTorch CPU index; pip --no-cache-dir;
  IJulia kernels started with `IJulia.run_kernel()` (the old kernel.jl entry died); E9 adds cm-super and dvipng (attempt 1
  log: matplotlib usetex needs cm-super). Checked only on synthetic packages (a pinned numpy, a julia-1.9 notebook, a
  suffix-resolved read), never by rerunning a held-out package. All 29 packages are then run fresh.

## code-v4infra2 addendum (23 Nov 2026, 12:45 GMT): frozen before any held-out v4infra2 run
Second disclosed infra rerun (owner decision 23 Nov 11:24). Runner verify/formal/code_eval_v4i2.py wraps code-v4infra unchanged and adds: C1 system C++ toolchain (Debian g++ 14.2 / build-essential, visible in the sandbox) for torch.compile and compiled extensions; C2 R C++ standard clash resolution (user Makevars: CXX11STD = -std=gnu++14, so cpp11-plugin code compiles against headers that need C++14); C3 GitHub / versioned R packages that a package's own R scripts request via remotes/devtools::install_github("owner/repo@ref") or install_version("pkg","ver") are pre-installed at exactly that ref/version in a network-enabled bwrap sandbox whose only writable path is the remote library; resolved commit (RemoteSha) recorded; at run time those calls are no-ops when the package is present (the run sandbox stays offline). Multi-script master-order: no change (v3 entry rule already runs a documented master script when present). P paper-target lever: open-access paper text fetched blindly from manifest title/DOI (title similarity >= 0.9; v4i2/paper_fetch.py, indexes v4i2/PAPERS_INDEX_*.json), table-like decimals (>= 3 significant digits on lines with >= 3 numeric tokens) extracted and frozen in v4i2/TARGETS_FROZEN.json (commit 892aac195, before any v4i2 held-out run); match against all new/modified text outputs + captured stdout/stderr with decoy chance and binomial p. Thresholds 20 targets / coverage 0.5 / p < 1e-6 fixed before dev results. P only nominates for the blind hand check; it never changes the outcome label.
Dev validation (no held-out data used): positive control 21419250 replicated, 151/163 targets (coverage 0.93, decoy chance 0.17, p 4e-99); negative control 0 false passes on 18 mismatched dev pairs and 0 on 52 dev-token vs held-out-target pairs; synthetic smoke fixture (verify fixtures at lean_eval/code/smoke_v4i2): C2+C3 R script with install_github("r-lib/rematch2@v2.1.2") + RcppArmadillo cpp11-plugin code reproduced (rc 0), C1 python script compiling C++ with g++ in the sandbox reproduced. EG review: GO with conditions (EG_LOG, code-v4infra2 entry); conditions adopted above.
Set: the same 29 held-out public-data packages (ELIGIBILITY_22nov). Outputs: new dirs results/code_heldout_code-v4infra2 and results/code_heldout_b2_code-v4infra2. Reported side by side with frozen v2 and v4infra; not a clean held-out estimate. Headline: hand-confirmed full replications only. Freeze: v4i2/FROZEN_V4I2_HASHES.json.

## code-v4infra3 addendum (drafted 23 Nov 2026 13:45 GMT; becomes binding at the freeze commit recorded below)
Owner decisions 13:06, 13:24, 13:31 GMT. Runner verify/formal/code_eval_v4i3.py = code-v4infra2 unchanged + X1 author-machine executable paths -> same tool on PATH, every substitution logged with tool version; X4 README-listed command lines with arguments run in README order; X5 per-script working directory when README/numbered scripts sit in different folders; X2 deposit-date libraries (v4i3/x2.py) as a single pre-registered rerun when a script fails to execute and the package pins no versions; the rerun is then always the official result (default kept, flips reported). Outcome rule, paper-target thresholds (20 / 0.5 / 1e-6, nomination only) unchanged.
HEADLINE: the fresh b3 public-data batch (sets/code_heldout_b3.json), never run by the code track before. Eligibility from metadata only: README restricted-data rule (ELIGIBILITY_b3.json, 22 Nov) plus commercial-solver exclusion on README/code text (v4i3/eligibility_b3.py -> results/ELIGIBILITY_b3_v4i3.json): 21 of 27 eligible. Paper texts fetched blind (v4i2/paper_fetch.py, v4i3/PAPERS_INDEX_b3.json); targets frozen in v4i3/TARGETS_B3.json (commit 537d99644) before any b3 code run; 17 of 21 have a paper text, 10 have >= 20 targets. Output results/code_heldout_b3_code-v4infra3; score v4i3/score_b3.py; headline = blind hand-checked full replications only, with Wilson CI over the 21.
DIAGNOSTIC only: v4i3 on the 29 (classes read from their logs; EG condition).
Dev validation (dev/dev3 only): positive control 21419250 must stay replicated; no dev outcome worse than v4infra2; negative-control sweep (v4i3/negsweep.py) 0 passes over coverage 0.2-0.5 x p 1e-2..1e-6. EG: X1/X4/X5 Selfhost GO, Haiku dev-only GO with 7 conditions; X2 Selfhost GO, Haiku GO with 7 conditions; free third reviewers rate-limited (disclosed).
FREEZE (23 Nov 2026 ~13:58 GMT, owner allowance 13:51: freeze once the positive control and finished dev packages show no regression if dev R source builds would delay b3 by hours). Dev under the final code at freeze: 21419250 replicated (positive control holds). Earlier pre-final v4i3 dev run (X1/X4/X5, before X2 and logging; runs/code_dev_v4i3_prefinal): 21419250 replicated, 13732512 could-not-run, 16895137 could-not-run = same as v4infra2 (no regression). X2 end-to-end synthetic fixture (lean_eval/code/smoke_v4i3: pandas DataFrame.append removed in pandas 2): default not-runnable -> X2 rerun with deposit date 2022-06-01 (CPython 3.10, pandas 1.4.2) reproduced. STILL PENDING at freeze (final code, runs/code_dev_v4i3 and runs/code_dev3_v4i3; reported when done, never used to change v4i3): 13732512 (X2 R snapshot source build in progress), 16895137, 14968870, 15044955, 20801242, 19866751, 19614763, 19568729. Hashes: v4i3/FROZEN_V4I3_HASHES.json.

## Addendum code-v4infra4 (v4i4), written 23 Nov 2026 ~15:46 GMT, before freeze and before any b4 run
Owner decision 23 Nov 14:53 GMT. Fourth separately disclosed infrastructure round, `code_eval_v4i4.py` (imports frozen v4i3 unchanged). Fixes Y1 (create missing RELATIVE output folders), Y2 (install R source packages bundled in the replication folder, offline, when a script loads them and they are not installed), Y3 (numbers in .rds/.RData/.rda outputs enter the same shipped-vs-regenerated comparison and paper-number match; integer-valued numbers dropped, data frames/matrices > 1000 rows and vectors > 10000 skipped, files > 50 MB or > 200000 kept numbers not compared; EG conditions), Y4 (runtime install.packages/update.packages no-op for installed packages; CRAN mirror option set). Outcome rule, tolerance, regenerated-file rule, paper-target lever and thresholds are unchanged.
Scope: built and validated on dev packages only; applied ONLY to the fresh batch b4. Never re-applied to b3 (b3's headline stays frozen v4i3).
b4 (pre-registered in `lean_eval/code/b4_rule.json` before any b4 download): Zenodo community ej-replication-repository, newest first, same per-record screen as b2/b3 (R/Python, <= 300 MB), excluding ids used in any earlier set. The whole community (605 records) gives 23 passes, so b4 = those 23 (`sets/code_selection_b4.json`). Eligibility from README/code text only (v2/eligibility.py restricted-data rule + commercial-solver regex, `v4i4/eligibility_b4.py`); paper targets frozen (`v4i4/TARGETS_B4.json`) before any b4 run. Headline for b4 = blind hand-checked full replications among eligible packages (`results/B4_HANDCHECK.json`, `v4i4/score_b4.py`).
Freeze condition: synthetic fixtures for Y1-Y4 pass (incl. a negative .rds fixture that must give a mismatch); positive control 21419250 still replicated; no finished dev package worse than under v4i3; paper-target negative-control sweep with Y3 numbers included gives 0 passes at the frozen thresholds. Dev packages still pending at freeze will be listed here.
FREEZE v4i4 (23 Nov 2026 ~17:53 GMT): fixes Y1-Y7 (Y5 package-local Python modules, Y6 README placeholder arguments dropped, Y7 pre-install skips package-own module names; EG entries in EG_LOG.md). Freeze conditions met: synthetic fixtures 999000002-999000005 pass (incl. negative .rds fixture -> mismatch); positive control 21419250 replicated 492/492 on the final code (runs/code_dev_v4i4_final2); no finished dev package worse than under v4i2/v4i3 (13732512, 16895137, 20801242, 19614763, 19866751 all could-not-run as before); negative-control sweep 0 passes (results/NEGSWEEP_v4i4.json; no dev package wrote .rds, Y3 covered by the synthetic fixture only). Dev packages pending at freeze: 19568729 (running), 14968870 and 15044955 (not run under v4i4). Hashes in v4i4/FROZEN_V4I4_HASHES.json. b4 package downloads were deleted at 17:41 for disk (guard) and must be re-fetched and byte-verified against sets/code_heldout_b4.json before the b4 launch.

## Addendum b5 (selected population), written 23 Nov 2026 ~18:05 GMT, BEFORE any b5 record is screened, downloaded or run
Owner decision 23 Nov 17:53 GMT. Purpose: estimate how often packages that are known to be complete and public-data replicate under frozen code-v4infra4. b5 is a SELECTED population: rates on it are not general economics rates and are reported separately from b1-b4.
Source choice (metadata only): openICPSR / AEA packages skipped because downloading requires an ICPSR account (no sign-ups). b1-b4 already came from Zenodo communities whose journals run pre-publication reproducibility checks (REStud, Econometric Society, EJ), so "verified journal" alone is not new; the new lever is a self-contained-package rule. Source = Zenodo community `jeea_replication` (JEEA; curation policy: packages accepted only after the official reproducibility checks), newest first, then `ectj-replication-repository` (Econometrics Journal; pre-acceptance reproducibility checks). Zenodo open-access download, no login. Ids used in any earlier set excluded.
Eligibility, in order, decided before any run from Zenodo metadata, file listings and README/code text only:
 B5-1 access_right open and a licence recorded on the record (licence id stored per package);
 B5-2 same per-record screen as b2-b4 (R and/or Python code, size <= 300 MB);
 B5-3 restricted-data README rule (v2/eligibility.py) and commercial-solver regex (as b3/b4);
 B5-4 self-contained: neither the Zenodo description nor any README matches OMIT = r"not included|must be (downloaded|obtained|requested|purchased)|available (up)?on request|upon request|synthetic|simulated data|fake data|publicly shareable|excluded from (the|this) (replication )?package|cannot be (shared|redistributed|made public)|need(s)? to (download|obtain|request)|download (the )?(raw )?data from|confidential".
b5 = the first 25 eligible records in that order (fewer if the sources run out). To limit disk, each package is downloaded, its README/code text extracted and the archive deleted (sha256 recorded); packages are re-fetched and byte-verified before the run. Paper targets frozen blind (same paper fetch and targets rule) before any b5 run. Run under frozen code-v4infra4 (no new infra), after b4 or alongside it if RAM allows. Headline for b5 = blind hand-checked full replications among eligible b5 packages, reported as a selected-population rate.

## Addendum b5 extension, written 23 Nov 2026 ~18:45 GMT, BEFORE restud-replication is screened for b5 and before any b5 run
The two pre-registered b5 sources ran out at 9 eligible (jeea 7 + ectj 13 screen passes -> 9 eligible). To reach the planned 25, b5 continues with the Zenodo community `restud-replication` (Review of Economic Studies; the Data Editor checks before publication that the code runs and reproduces the manuscript's results; open Zenodo download, no login), newest first, same per-record screen and the same B5-1..B5-4 rule unchanged, excluding every id used in any earlier set (incl. the 22 REStud packages of b2), until b5 has 25 eligible packages or the source is exhausted. Paper targets for the added packages frozen blind before any b5 run. The b5 headline stays a selected-population rate, with the per-source split reported.
b5 extension result (23 Nov ~19:05 GMT): restud-replication screened in full (560 records, 38 screen passes), all 38 already used in b1/b2/dev, so 0 added. b5 = 9 eligible packages (6 JEEA, 3 EctJ). No further source added without a new pre-registered addendum.

## Addendum b5 source check, 23 Nov 2026 ~19:10 GMT (rule written before any screening of these sources)
Rule (owner 19:03): a candidate source is added to b5 only if its published data/code policy (journal or repository web pages, metadata only) documents a reproducibility check before publication. Candidates: SERIEs (Zenodo `jsea-series-replication`) and Economica (Zenodo `economica`).
Result: SERIEs - Zenodo curation policy only says packages are accepted for papers accepted in SERIEs; the Springer submission guidelines contain a generic research-data policy (data availability statement) and no reproducibility check or data editor: NOT added. Economica - the Zenodo community has no curation policy and 0 records; no Economica-specific policy beyond Wiley's generic data-sharing tiers and a 2023 commissioned report on a possible policy: NOT added. b5 stays at 9 packages (6 JEEA + 3 EctJ). Neither source was screened.

## Addendum: secondary measure "verified numbers" (owner 23 Nov 19:11), written and committed BEFORE any b5 outcome exists
Pre-declared secondary measure, reported separately from the full-replication headline (which stays: blind hand-checked full replications). Applies to b4 and b5 (frozen v4i4) and, as a diagnostic, to b3. Computed by `b5/score_verified.py` from the saved run records only, never hand-adjusted:
 VN1 matched output numbers = numbers_compared - mismatches, i.e. numbers in shipped output files that the run REGENERATED (rewritten by the run) and that match the shipped value under the frozen tolerance; per package and summed. Files the run did not rewrite never count.
 VN2 matched paper numbers = paper_target.found, i.e. frozen blind paper targets (table-like decimals from the paper text) found among the run's regenerated numbers, reported next to the chance expectation (targets x chance_rate) and the binomial p-value; VN2 counts toward the "paper-number evidence" flag only when p < 1e-6 and coverage >= 0.5 (the frozen v4i2 lever thresholds).
 Reported per package: VN1, VN1 share (VN1 / numbers in shipped outputs), VN2, VN2 expected by chance, p. A package with VN1 > 0 or the paper-number flag is "partially verified"; this is NOT a replication and never changes the outcome label.

## Note (owner 23 Nov 19:12): replicability-criteria eligibility and honest denominators (written before any b5 outcome)
Only packages meeting pre-declared, metadata-only criteria are run (data included and public, no commercial-solver or restricted components). For b5 this is exactly the B5-1..B5-4 screen fixed at 18:05 (before screening); for b4 the b3-style rule (restricted-data README rule + solver regex); no further criterion is added and nothing is excluded after outcomes are seen. Denominators reported with every rate:
 b5: 212 records in the two sources -> 20 pass the language/size screen -> 9 eligible under B5-1..B5-4 (restud extension: 560 records, 0 unused passes). Rates are "of 9 eligible (of 20 screened, of 212 records)".
 b4: 605 records -> 23 pass the screen -> 15 eligible.
 b3: 21 eligible of 27 screened.
Lean track: the corresponding rule (only claims judged formalisable from the claim text/metadata, decided before any proof attempt) is not yet frozen; any such rule will get its own pre-registered addendum before use, and claims screened vs eligible will be reported.

### Addendum (23 Nov 20:30, before b5 ids 22643167 / 18890696 / 20821606 finished): host-memory protection
After the host service was OOM-killed (~20:07), all evaluation processes (b3, b4, b5 lanes and descendants) run with
oom_score_adj 1000 so the kernel kills an evaluation process before the host service. New b4 lanes, and each new b4
package, start only when MemAvailable >= 4000 MB. No change to the frozen v4i4 pipeline (no core/worker caps: v4i4 sets
none, so none are added). Pre-declared rule: a package whose run is ended by the kernel OOM killer (dmesg record matching
a process in its tree) is labelled "infra-killed", not scored as an outcome, and rerun once alone under the same frozen
code when MemAvailable >= 6000 MB; the rerun's outcome is the scored one. Disclosed in the score file.
