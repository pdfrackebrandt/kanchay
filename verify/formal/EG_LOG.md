# EG review log (anonymous free-model reviewers; the prompts carry no names, repository names, URLs or paths)

## Protocol v1, before freeze (21 Nov 2026)

| Round | Reviewer | Verdict | Valid points adopted |
|---|---|---|---|
| 1 | Qwen-27B (local) | GO | none new |
| 1 | Nemotron-3-Ultra | NO-GO | Calibrate judges on planted mutants. Freeze exact IDs and hashes. Pin models. Wilson intervals. State that the faithfulness gate judges the claim, not its negation. Allow instances, with soundness resting on the axiom check. |
| 1 | ERNIE-5.5-flash | (empty reply) | none |
| 2 | Qwen-27B | GO | none new |
| 2 | ERNIE-5.5-flash | NO-GO | Judges told to unfold local definitions. Disjoint model rosters. Paper-level cluster bootstrap, headline over all claims. Single-thread BLAS. could-not-run causes split. More mutant classes. |
| 3 | Nemotron-3-Ultra | NO-GO | Missing-data cause. Most other points assumed local weights or accounts, which do not apply. |
| 3 | ERNIE-5.5-flash | NO-GO | Triviality gate (conclusion holds without the hypotheses). `simp_all` over local definitions in the vacuity gate. Dropped-conjunct mutant. The adjusted count labelled an estimate, not a bound, and applied to disproofs too. Stronger model on the direct judge. Shipped-match and paper-match reported separately. |
| 4 | Nemotron-3.5-Super | NO-GO | Check served-model identity on OpenRouter. Notation disallowed again. Remaining points recorded as limits: no opaque-placeholder test, no pdftotext normalization, no false-rejection control. The seed point is a misreading: the second seed only marks numbers that vary between runs. |
| 4 | Qwen-27B | GO | Served-model check, done. |
| 4 | Gemma-4-31B | (rate-limited, no reply) | none |

Decision: freeze v1 after round 4, with every valid point either fixed or listed as a known limit in `PROTOCOL.md`.

## v2 changes (formal-v2, code-v2), before any v2 run

| Reviewer | Verdict | Valid points adopted |
|---|---|---|
| Qwen-27B | GO | The huge-exponent tolerance returns no extra tolerance (0) instead of infinite, so no token can match for free. |
| Nemotron-3.5-Super | NO-GO | Tolerance fixed as above. Placeholder definitions (a Prop defined as True or False) and `...` are rejected deterministically. The report gives the number of statement attempts used, so a statement found within v1's 3 attempts can be told apart from one that needed attempts 4 or 5. Missing packages stay visible as library() errors. Lockfiles: still a known limit. |

## v2 additions (local-model timeout, README-guided entry point, symlink entries), before any v2 run

| Reviewer | Verdict | Valid points adopted |
|---|---|---|
| Qwen-27B | GO | none new |
| Nemotron-3.5-Super | NO-GO | Packages run through the README-guided entry point (rule `llm_readme`) and packages with symlink entries are reported as separate strata, not silently folded into the headline. The README goes only to the local model. A failed or non-JSON reply falls back to the v1 "no entry point" outcome. Timeouts count as failed attempts in a fixed denominator. |
| ERNIE-5.5-flash | NO-GO | Temperature 0 for the entry-point call. Symlink placeholder files are excluded from entry-point candidates and listed in the result. Paths must be in the package's own file list; the working directory must lie inside the package. Known limits: a README-chosen script may only read shipped outputs (the same limit as v1's rule-based entry points); no human audit of `llm_readme` picks. |

## v2 additions (vacuity feedback inside the statement step; faithfulness gate before the prover), before any v2 run

| Reviewer | Verdict | Valid points adopted |
|---|---|---|
| Qwen 3.8 27B | GO | none new |
| Nemotron-3.5-Super | NO-GO | Report the full funnel with one denominator (claims, elaborated, vacuous by reason, judged unfaithful, faithful, proved, disproved). Its first two points misread the design: a proof of a gate-rejected statement is never counted as proved; the outcome stays could-not-state and the proof is only counted in the rejected-as-unfaithful line, now labelled a 1-attempt lower bound. v2 is frozen on dev only, before any held-out v2 run. |
| ERNIE-5.5-flash | (rate-limited, no reply) | none |

## Freeze of formal-v2 / code-v2 (after the dev comparison, before any held-out v2 run)

Dev evidence: Lean 25 claims, v1 elaborated 11 / faithful 0, v2 elaborated 18 / faithful 0, outcomes identical (25 could-not-state). Code 5 packages, identical outcomes (1 replicated, 1 partial, 3 could-not-run), partial match share 0.962 -> 0.971.

| Reviewer | Verdict | Valid points adopted |
|---|---|---|
| Qwen 3.8 27B | GO | none new |
| Nemotron-3.5-Super | NO-GO | v2 is labelled "no outcome gain over v1 on dev; upstream gain only (more statements elaborate)". The two runtime caps (300 s remote socket wait, 2000-token prover output) were added after the dev run; this is recorded as a limit, and dev is re-run under the exact frozen v2 configuration alongside the held-out runs, with any difference reported. Not adopted: more dev data or containerised packages before scoring (recorded as limits); the funnel and the outcome taxonomy are different views, not overlapping outcomes. |
| Gemma-4-31B | (rate-limited, no reply) | none |

Decision: freeze v2 and score held-out batches 1 and 2 once each.

## v3 candidate (22 Nov, dev only)
Prompt: anonymous plan for definition retrieval, error-class hints with premise search, roundtrip semantic repair, and two code-track
R repairs (path resolution, session carry-over).
- Round v3: Qwen 3.8 27B GO; Nemotron-3.5-Super NO-GO; third reviewer unavailable (404). Objections: judges see context the
  back-translator lacks; critic from the formalizer's family; false "verified" must be defined against the paper; ambiguous suffix
  matches; variance.
- Changes made: judges are told the excerpt may be incomplete or wrong and unsupported modelling is a DIVERGE; the critic is now from
  a different family (Gemma) than the formalizer and both judges; a binding third check (Ling, then Gemma) must also say FAITHFUL
  before any proof counts, failing closed; suffix matches are unique-only (otherwise v2 behaviour); single held-out runs are labelled
  as such.
- Round v3b: Nemotron-3.5-Super NO-GO with conditions (binding audit, critic family, code isolation, labelling); Gemma and Ling 429.
  Adopted: binding audit, no critic fallback to the formalizer family, labelling. Not adopted: showing critic output to the gate
  (it would couple the gate to the repair loop); removing session carry-over (kept, judged by the dev rule and disclosed).
- Adoption still requires the dev Pareto rule: no dev metric worse and 0 false verified.
- Availability deviation (22 Nov ~15:30 GMT): every Gemma, Ling and OpenCode Zen free endpoint returned 429 for this account, so the
  critic falls back to the formalizer's model (Qwen 3.8 27B) and the binding audit falls back to ERNIE as a direct judge (it is the
  back-translator in the gate, never a judge). Both fallbacks are logged per call. This weakens independence against the v3b
  condition; disclosed rather than hidden.

## v4 round (22 Nov, about 16:45 GMT): head-to-head plan and v4 candidate
Prompt: anonymous (no names, repos, URLs or paths); /workspace box copy prompt_v4.txt. Reviewers: local 27B (GO with conditions: report uncertainty, no chance gains), free Nemotron-3.5-Super (NO-GO unless conditions), third reviewer unavailable (ERNIE 429 then timeout, Nemotron-3-Ultra 400). Deviation: 2 of 3 reviewers.
Conditions and responses:
1. Backend swap in the baseline. The published method's structurer and local-repair models are fine-tuned GPU models that cannot run here; only its API path plus global compiler-feedback repair runs. This is disclosed in H2H_22nov.md as "API path, local model", and the comparison is also made against our v2, which has no premise search or excerpt, so tool advantages are separated from method advantages.
2. Hermetic code runs. The run itself stays network-less; packages are installed outside the sandbox, as the frozen pre-install step already does. Both the one-shot outcome (env_repair.first_run) and the repaired outcome are reported, and the install goes to a separate package cache so the running held-out jobs see no change.
3. Decomposition unseen by judges. Intended: the gate is unchanged. The binding audit (v3) already checks that every hypothesis maps to a paper condition and fails closed; "vacuous" is the frozen check (inconsistent hypotheses or trivially true goal); "false verified" means a proved/disproved verdict on an unfaithful statement found by hand audit.
4. Final claims come from the frozen held-out batch only; dev decides adoption only. Already the protocol.
Verdict: proceed with dev runs under these conditions.
v4 round, third reviewer (22 Nov, about 16:38 GMT): every free family not already used was unavailable, so the owner-approved paid last resort was used (Claude Haiku 5.5 through ecc/ops/model_fallback.py, shared ledger, $270 cap). This restores three independent families: local 27B, Nemotron, Claude. Verdict: NO-GO for adoption as written; running the baseline and developing v4 on dev is fine. Conditions and responses:
1. Equal budget: per-arm counts of LLM calls and prover attempts are reported in H2H_22nov.md; the prover budget is the same frozen one for both arms.
2. Adoption on held-out: dev is used only for the Pareto regression check; the frozen winner and the baseline run once together on batch 3, paired, with Wilson intervals.
3. Ablations: each of A1 to A4 is run on dev as a separate switch before freezing (v4 file flags), and a component that does not help on dev is dropped. Held-out ablations are not run (one held-out run per frozen version).
4. Family overlap: the critic (local 27B) is never a judge; the judges are Nemotron-family models; the auditor family is recorded per call. A2 definitions are part of the statement the judges and the auditor see.
5. Zero false verified is reported with its Wilson upper bound; every newly faithful statement gets a hand audit.
6. Env repair: B1 results are a separate "env-repaired" tier with installed package versions; the one-shot outcome stays the headline.
7. Metrics and the "worse" test are pre-declared in H2H_22nov.md before any v4 or baseline score is read.
Verdict: proceed with dev runs and ablations under these conditions.

## v5 round (22 Nov, about 17:15 to 17:45 GMT): Claude Haiku as translator (owner approval 22 Nov 17:09 GMT)
Prompt: anonymous (prompt_v5.txt on the box). Reviewers: local 27B (GO with conditions: robust handling of unavailability, manual verification); Claude Haiku 5.5 (reviews the plan and gate only, not its own output; NO-GO as written); Nemotron-3.5-Super (third family, after an empty reply and a retry; NO-GO unless conditions, below).
Haiku conditions and responses:
1. Matched ablation: v4 is v5 with the local 27B as translator (same pipeline), and DSR is scored by the same frozen gate; both are reported next to v5. The v5 binding audit is stricter (two auditors), so v5 faithful counts are conservative relative to v3/v4.
2. Model snapshot, decoding and refusals: model id claude-haiku-5-5 is pinned in the freeze with default sampling (temperature is rejected by the API) and 16000/8000 output tokens; every call is in the shared ledger and the per-claim raw log; refusals or failures are counted as unstated by cause. The budget cannot be hit on dev (cost so far is cents against $270).
3. Hand audit blind to version, plus a fixed sample of 10 gate-rejected compiled statements to measure false negatives: adopted (H2H_22nov.md).
4. Disproof: the disproof target is the negation of a gate-faithful statement, so it inherits that statement's faithfulness; hand audit covers it.
5. Vacuity check (frozen) and the first statement are logged for every restatement; restatements see only the non-gating critic's problems, never the gate verdicts.
6. "Clearly better" pre-registered (H2H_22nov.md: at least +3 faithful with exact McNemar, Bonferroni over four comparators); held-out batch 3 (November 2026 papers) frozen at 6edc39594 before any v5 result.
7. 0 false verified is reported with its Wilson upper bound and is not a rate guarantee.
Deviation: v5 dev attempt 1 (2 claims) was discarded because Haiku's adaptive thinking consumed the 4000-token budget and returned empty replies; relaunched with 16000/8000 tokens.
Nemotron conditions and responses:
1. Decision rule pre-registered (H2H_22nov.md); "non-vacuous" is the frozen vacuity check (conclusion True, or conclusion holding without the stated hypotheses, or inconsistent hypotheses).
2. Intent to treat: all 50 claims are the denominator; unstated, unavailable and refused claims count as not faithful.
3. Restatements: up to 2 critic-guided rounds, as in v3/v4 (pre-registered); faithful at the first statement is also reported, so the gain from extra gate attempts is visible.
4. Hand audit: every gate-faithful statement (proved or not) plus 10 sampled gate-rejected ones, blind to version. One auditor only, so no inter-rater figure; disclosed.
5. Model pinned as claude-haiku-5-5 (alias, model list of 22 Nov); training cutoff not checked; batch 3 papers date from November 2026.
6. Unequal budget against DSR: disclosed; DSR is reported as a secondary comparator, and the primary comparison is v5 against v4 (same pipeline, different translator).
7. Compile repair: the frozen statement checks still apply (no sorry, axioms or set_option in the statement; kernel axiom check on proofs); the binding audit compares the final statement with the paper.
Verdict: proceed with the dev run under these conditions.
Deviation: v5 dev attempt 2 discarded after 1 claim per set, because the back-translator was unavailable (free endpoint returned empty or 429); the local 27B was added as the last back-translator fallback (not a judge) and the run was restarted.

## Reliable binding audit (22 Nov, about 18:25 GMT)
Problem: the binding auditor chain (Ling, Gemma, ERNIE) failed or returned empty, so statements that passed both judges were blocked by infrastructure (v5 dev: 2609.00799v1 Propositions 1 and 2).
Change: h2h/reliable_audit.py, the same audit question and parse with a pinned pool of free, non-Claude, known-family models (h2h/auditor_pool.json, ordered by a probe at 18:22 GMT; only ERNIE answered the probe, and the other six were rate-limited at that moment but stay in the pinned order). The judges' family for the claim, Claude, the local Qwen model (it has its own audit in v5), a 1.7B model and models of unknown family are excluded. Each model is tried twice with backoff and jitter, then the next; rounds repeat; the audit fails closed only after at least 12 tries over at least 30 minutes (hard stop 60 minutes). The first parsable verdict is final. Used by h2h/gate_rerun.py for every arm alike and by the frozen candidate; running processes are untouched.
Reviewers (anonymous prompt prompt_audit.txt): local 27B GO with conditions (report all try and failure counts; keep the 60-minute stop); Claude Haiku (reviewing the audit design, not its own output) GO with conditions; Nemotron-3.5-Super NO-GO unless conditions.
Responses:
1. Silence is not a verdict: each model now gets two tries in a row before the next; every try, model and cause is logged per claim (reliable_auditor rows in the raw log), and the model that answered is reported.
2. Pool pre-registered: auditor_pool.json is committed before any rerun verdict is read and is not reordered.
3. Whole population: the gate rerun now re-audits every claim whose two judges said FAITHFUL (not only the unavailable ones), in every arm, and reports old against new audit agreement.
4. Thresholds pre-declared (12 tries, 30 minutes, 60-minute stop); the number of claims hitting each bound is reported.
5. Two independent FAITHFUL verdicts: in v5/v5s the audit already needs two families (local Qwen with the same retry rule, plus one pool family), on top of the two judges; for v3 there is one pool audit, as in v3 itself. DIVERGE or UNCERTAIN is never retried on another model, so a lenient model cannot be shopped for.
6. Family labels come from the model id's publisher (baidu, google, inclusionai, deepseek, xiaomi mimo, tencent hunyuan); models whose publisher is not stated are excluded.

## v6 candidate (23 Nov, about 01:50 GMT): paper setup context for the translator
Prompt: anonymous (prompt_v6.txt). Reviewers: local 27B GO with conditions; Claude Haiku (reviews the design, not its output) GO for the exploratory step with conditions; Nemotron-3.5-Super conditional GO for the exploratory step, NO-GO for the full arm unless the gate sees the same context or out-of-excerpt notions are barred.
Responses: the context rule is fixed and claim-independent (setup_context.py; the setup length per claim is logged as setup_chars); the gate stays on the local excerpt, which is stated explicitly (stricter: an out-of-excerpt notion can only make the judges less sure); a mechanical scan of out-of-excerpt definitions is added to the hand audit; the full-arm rule was written into H2H_22nov.md before any v6 result; spend caps: v6s $10, v5s $25, the shared $270 ledger; held-out stays untouched until a freeze. The full-arm rollout needs its own decision after the exploratory step.

## v7 candidate (23 Nov, about 02:44 GMT): audit-feedback repair loop
Prompt: anonymous (prompt_v7.txt). Reviewers: local 27B GO with monitoring of availability; Nemotron-3.5-Super NO-GO unless conditions; Claude Haiku (reviews the design, not its own output) NO-GO as written, GO under conditions.
Responses:
1. Only final-gate passes count: a claim is faithful only after both judges, the round's binding audit, the second independent audit and the Qwen audit all say FAITHFUL; gate-unavailable is its own reported category and stays in the denominator of 50.
2. Comparators: the v7 gate adds audits to the v5 gate, so it can only remove passes; the comparators already have 0 faithful, so rerunning them through it cannot change the rule's outcome. Stated in the addendum.
3. The gate-unavailable rule is declared before any run (addendum): gate-only rerun of the same final statement, separate line, no extra repair rounds; results are given with and without those claims.
4. Weakening: the frozen vacuity check runs on every restatement; the blind hand audit (arm labels hidden; one auditor, disclosed) checks that every hypothesis and quantifier range of the claim is kept, not only the judges' sense of faithful.
5. Independence under scarcity: the second auditor must come from a family that judged, audited and objected nowhere in the claim, and it fails closed otherwise; the number of distinct binding-auditor models used is reported, and if it is one the rounds are not described as independent draws.
6. No-repair ablation: faithful at round 0 is reported from the same run, so the gain from feedback is visible.
7. Writer pinned (claude-haiku-5-5), gate prompts unchanged from the frozen versions, code hash recorded in the addendum before the run; dev only, provisional until a frozen held-out run.
Verdict: proceed with the dev run under these conditions.

## v7 judge-availability retries (23 Nov, about 03:35 GMT)
Problem: in v7 attempt 1 (started 02:46 GMT, stopped 03:30 GMT) the first 2 finished claims both failed closed because the back-translation judge returned no verdict (rate limits) while the direct judge had said FAITHFUL. Attempt 1 is discarded and kept in runs/dev_v7_attempt1 (disclosed).
Change: a missing back-translation reruns the frozen back-translation-plus-judges step (only when no back-translation exists, so no judge is ever asked twice); a judge with no parsable verdict is asked again (same frozen chain and prompt, temperature 0), up to 5 retries with backoff; a given verdict is never asked again; the gate still fails closed after that.
Prompt: anonymous (prompt_v7b.txt). Reviewers: local 27B GO with conditions; Claude Haiku (design only) GO with conditions; Nemotron-3.5-Super GO with conditions (NO-GO without them).
Responses: judges already decode at temperature 0 (frozen models.call default); a retried verdict counts exactly like a first-try verdict; retries per claim are recorded (judge_retries per round) and the report gives passes split by whether any retry was needed, with every pass hand-audited blind anyway; retry caps and backoff are fixed now and not tuned on dev scores.

## code-v4infra (23 Nov 2026, about 10:00 GMT): rerun of the 29 held-out public-data packages after infrastructure fixes
Prompt: anonymous (lean_eval/eg/prompt_code_v4i.txt). Reviewers: local Qwen 3.8 27B GO with conditions; Nemotron-3.5-Super GO with conditions; Claude Haiku (reviews the design, not its own output) GO only as a disclosed post-hoc diagnostic rerun, NO-GO as a held-out result.
Responses (all adopted): 1. Headline and every table say the fixes were chosen from the v2 held-out error classes, so v4infra is an environment-repaired rerun on the same held-out set, not a clean held-out estimate and not a generalisation claim. 2. Side-by-side v2 vs v4infra per package with the fix signal (score_v4i.py). 3. Only blind hand-checked full replications of the paper's own numbers count; partials never count. 4. No runner-only/environment-only ablation on held-out (disclosed); attribution is per package from the logs. 5. Resolved versions of pinned/Julia/error-driven installs recorded in each code_check json (infra_v4i, env_repair); the v4 script-hash audit result is reported. 6. Resource envelope published (12 GB address space, 3 GB swap, 7200 s, threads +4000). 7. Runner, scorer and hand-check rule hashed (FROZEN_V4I_HASHES.json) before scoring. 8. These 29 packages cannot validate later changes; a fresh set (b3) is needed for that.
Verdict: GO under these conditions.

## code-v4infra2 candidate (23 Nov 2026, about 11:50 GMT): C1-C3 infra round 2 and the paper-target lever P
Prompt: anonymous (v4i2/prompt_code_v4i2.txt). Reviewers: local Qwen 3.8 27B GO with conditions (hand-check every replicated; report discrepancies with earlier runs); Nemotron-3.5-Super GO for C1-C2, C3 only if disclosed as installing what the package's own scripts request, NO-GO for P as headline replication evidence; Claude Haiku (design only) reply truncated after the restatement (attack: inputs echoed in the paper), counted as no verdict.
Responses (adopted before any held-out v4infra2 run): 1. P never changes the automated outcome label: a pass only sets evidence.paper_target_pass and nominates the package for the blind hand check; the headline counts only hand-confirmed matches of the paper's main estimates. 2. The hand check covers every 'replicated' and every paper_target_pass, and records which matched numbers are main estimates versus inputs, N, parameters or descriptive statistics; near misses are reported. 3. Per package we report targets, found, coverage, decoy chance, p, the paper source and title-match, and save the regenerated token set for audits. 4. Negative control on dev (each dev package's regenerated numbers against other dev papers' targets) must give no pass; held-out negative controls are reported too (computed offline from saved tokens, never used to tune). 5. C3 is disclosed as installing exactly the GitHub refs / CRAN versions the package's own scripts request, with resolved commits. 6. Thresholds (20 / 0.5 / 1e-6) were fixed before any dev result and are not changed after.

## code-v4infra3 (X1, X4, X5) review, 23 Nov 13:30 GMT (prompt lean_eval/eg/prompt_code_v4i3.txt)
Pantera (Qwen 3.8 27B): GO. Haiku: NO-GO for headline use, GO for dev-only, conditions: (1) v4i3 results on the 29 are diagnostic (classes read from their logs), not a held-out estimate; (2) fresh output dirs, compare only regenerated files, flag regenerated files byte-identical to shipped ones (and confirm they were rewritten); (3) log every X1 substitution with resolved tool and version; (4) dev results per package vs v2/v4infra/v4infra2; (5) negative control across a threshold sweep; (6) any generalisation claim needs a fresh blind set not seen in the logs; (7) X2 reviewed separately. Nemotron (free): HTTP 429, retry pending. Responses: adopt all 7; (6) -> confirm on a fresh unseen batch (b3 manifest) before any general claim. Status: not frozen.

## code-v4infra3 X2 (deposit-date libraries) review, 23 Nov 13:50 GMT (prompt lean_eval/eg/prompt_code_v4i3_x2.txt)
Pantera: GO (monitor R build fallbacks). Haiku: GO with conditions: (1) trigger on execution failure only -> already so (rc != 0 or notebook error cells; numbers never trigger); (2) deposit date, uv freeze and PPM-installed list recorded per package in infra_v4i3.x2 (dates cached in infra_v4i/x2/dates.json, frozen with the run); (3) dev set disjoint from the 29 -> dev/dev3 only; headline only from fresh b3; (4) default vs rerun labels side by side with flip counts and rerun rate; (5) rerun 'replicated' counts only after blind hand check; packages with R fallback-to-current listed (x2.r.missing) and flagged; (6) pre-specified: the rerun is always the official result when triggered, whatever its outcome; (7) run sandbox stays offline; installs only outside it. Free third reviewers (Nemotron, Gemma, gpt-oss, Ernie): all HTTP 429 at 13:35-13:45; disclosed. Adopted all.

## v4i4 Y1-Y4 (23 Nov 2026 ~15:10 GMT, dev only, before any dev validation run)
Prompt `lean_eval/eg/prompt_code_v4i4.txt`; reviews `rv4i4_qwen.txt` (Qwen 3.8 27B), `rv4i4_haiku.txt` (Claude Haiku, reply truncated after the Y2 bullet). No free third reviewer tried (OpenRouter free models were returning 429 at 14:00).
- Qwen 3.8 27B: GO with conditions (rds numbers only count when regenerated by the run; negative control must still give 0 false passes; all new paths logged).
- Haiku: attack on Y3 (trivial matches on sample sizes/seeds/counts; data copies regenerate exactly from inputs; truncated comparison; more coincidental paper-target hits; positional matching); Y1 can let a broken package run to completion (compared file must be the one rewritten). No explicit GO/NO-GO before truncation; treated as GO-with-conditions only if all conditions are adopted.
Adopted before dev validation (dump_rdata.R changed): integer-valued numbers dropped; data frames/matrices > 1000 rows and numeric vectors > 10000 skipped; a file exceeding 200000 kept numbers is not compared at all (no prefix comparison); regenerated-file rule unchanged (only rewritten .rds/.RData count); paper-target negative-control sweep to be rerun with Y3 numbers included before freeze. Not adopted: named-path matching (the existing comparison is per file in order; a structural difference gives mismatches, which can only lower the label).

## v4i4 Y5/Y6 (23 Nov 2026 ~16:20 GMT, dev only, before freeze)
Prompt `lean_eval/eg/prompt_code_v4i4b.txt`; reviews `rv4i4b_qwen.txt` (Qwen 3.8 27B: GO), `rv4i4b_haiku.txt` (Haiku: GO with conditions).
Adopted: every Y6-dropped README line is logged (`infra_v4i4.y6_dropped`); if all README lines for a script are dropped, the script falls back to the frozen v4i3 plan (no arguments), the outcome rule is unchanged (no label can come from a dropped line); every Y5 import is logged (`[v4i4-Y5]` events in `infra_v4i4.y1_y4_events`, i.e. a provenance flag); the b4 hand check must record whether a replicated package used Y5 and confirm the local code is the package's own code computing the numbers; dev outcome counts (incl. could-not-run) reported before/after. Not adopted: excluding packages whose local modules write shipped outputs (all package code is the authors' code; the regenerated-file rule and the blind hand check apply as for any script).

## v4i4 Y7 (23 Nov 2026 ~17:50 GMT, dev only, before freeze)
Prompt `lean_eval/eg/prompt_code_v4i4c.txt`; Qwen 3.8 27B GO (`rv4i4c_qwen.txt`); Haiku GO with conditions (`rv4i4c_haiku.txt`).
Adopted: Y7 applies only to the new batch b4 (the motivating package is in b3, whose headline stays frozen v4i3; b4 was drawn from a different community before Y7 existed); skipped names are logged per package (`infra_v4i4.y7_local_not_installed`) and the b4 hand check of any replicated/nominated package records them; headline remains blind hand-checked full replications only. Not adopted: a with/without-Y7 double run of b4 (disk/time; Y7 can only remove pre-installs of names the package itself defines) and narrowing to the sandbox import path (Y5 resolves local modules at run time anyway).
Negative-control sweep with v4i4 dev tokens (`lean_eval/runs/negsweep_v4i4.json`; 4 dev packages with tokens vs 55 frozen target sets, 118 mismatched pairs): 0 passes at every threshold. Caveat: no dev package wrote .rds/.RData, so Y3's effect on the negative control is covered only by the synthetic negative fixture (999000004: shipped .rds differs -> mismatch -> failed).

## v4i5 (10 Dec 2026, dev and synthetic fixtures only, before freeze)
Owner request 10 Dec ("Can't we simply improve the stuff?"). Classes from the failure categories of the 40 held-out packages (logs only; `results/HELDOUT40_CAUSES_10dec.md`). Z1 R packages not on CRAN, Z2 library version clash overlay, Z3 display list on the default device, Z4 `sys.frame(1)$ofile` at Rscript top level, Z5 PPM Linux binaries first, Z6 PPM sysreqs apt install on load failure, Z7 common build headers and R for Python builds, Z8 CPU PyTorch, Z9 vector-listed R packages, Z10 absolute author input paths via the existing longest-suffix rule, Z11 volatile metadata removed from both sides before comparison.
Round 1 prompt `lean_eval/eg/prompt_code_v4i5.txt` (Z1-Z8, Z11): Qwen 3.8 27B GO with conditions (pre-registered rules for new packages; hand check of replicated labels) `rv4i5_qwen.txt`; Nemotron 3.5 Super NO-GO for headline use, GO as a disclosed secondary analysis with conditions `rv4i5_free2.txt`; a third free reviewer was rate-limited (429).
Round 2 prompt `prompt_code_v4i5b.txt` (adds Z9, Z10 and round-1 adoptions): Qwen 3.8 27B GO `rv4i5b_qwen.txt`; Nemotron 3.5 Super NO-GO for using the 40 rerun as evidence, conditional GO `rv4i5b_free2.txt`; Claude Haiku (last resort; free endpoints 429) NO-GO on the plan as written, engineering GO, with conditions `rv4i5b_haiku.txt`.
Adopted: (1) the 40-package rerun is a disclosed sensitivity analysis beside the frozen result, never pooled and never a method headline; the report says the fix classes were chosen from its failures. (2) Every package logs mismatches without Z11 (`infra_v4i5.z11_raw_mismatches`); a replicated label that has mismatches without Z11 counts as partial in the headline until a blind hand check (`v4i5/score_v4i5.py`). (3) Z1 order changed to CRAN Archive (deposit-date cap) first; GitHub / R-universe installs are logged as version departures. (4) Z10 substitutions, Z1 departures and Z2 overlays are logged per package and replications that used any of them are listed separately. (5) The hand check must be blind to the automatic label, Z11 status and mismatch counts. (6) Fresh batch b6 rule pre-registered before screening (`sets/b6_rule.json`, commit d2c24417f); outcome: 2 new screen passes, 0 eligible, so no fresh out-of-sample number this round.
Not adopted: disabling Z10 entirely (it reads the package's own shipped file; logged and listed instead); fixtures written before any fix (not possible retroactively; disclosed). Freeze after the final dev run below.

## 10 Dec 2026, round 3: code-v4infra5b (post-freeze defect fix, before any held-out outcome was read)
Trigger: dev package 19568729 (dev lane) exposed Z8 installing a PyPI CUDA torch (4.7 GB venv, disk to 1 GB) and Z6 apt 404s (stale index). Held-out lanes killed; 2 partial held-out outputs quarantined unread (lean_eval/runs/heldout_v4i5_aborted_quarantine), never scored; all 40 rerun from scratch under v4infra5b.
- Qwen 3.8 27B: GO with conditions (log disk-guard skips; all 40 before scoring; quarantined outputs unscored; no further changes without review).
- Nemotron 3.5 Super: NO-GO as written; conditions adopted: disk guard waits up to 2 h and a residual skip is a separate outcome never counted as replicated; apt update retried and marked done only on rc 0; no-date-cap torch fallback listed as a version departure; per-process uv cache in Z8b; thresholds reconciled (5600 MiB in both); CUDA audit of each venv and the cache; global UV_TORCH_BACKEND documented. Not adopted: removing the venv cleanup (paths are regex-limited to 12-hex venv keys, pip freeze of each venv is kept in the result JSON, cleanup only for venvs born during that package). Disclosed: frozen x2.py still shares one uv cache across lanes (pre-existing since v4infra3).
- Third free reviewer: endpoints 429/400.
Verdict: GO as a disclosed protocol amendment / sensitivity analysis, never pooled.

## 13 Dec 2026, Kanchay v5 plan (Components A/B/C, b6b prereg), before any v5 run, b6b listing or freeze
Prompts: lean_eval/eg/prompt_v5.txt (round 1), prompt_v5_r2.txt (round 2, plan + adopted conditions). Plan: v5/PLAN_V5.md.
- Round 1: Qwen 3.8 27B GO WITH CONDITIONS (rv5plan_qwen.txt: hash before launch, watch uncovered failures, no regression on 21419250/15044955); Nemotron 3.5 Super (free) GO WITH CONDITIONS (rv5_free.txt: 8 conditions: prereg + screening log, multiple-comparison correction, ban alias and unpinned GitHub installs, all-pairs negative sweep gating b6b, "paper-verified" separate from "replicated", side-by-side arms, B fixed before dev, no headline comparison to other benchmarks before a like-for-like run).
- All round-1 conditions adopted into PLAN_V5.md ("EG round 1" section) before any v5 run.
- Round 2: Qwen 3.8 27B GO WITH CONDITIONS, no new conditions (rv5plan_r2_qwen.txt); Nemotron 3.5 Super GO WITH CONDITIONS (rv5plan_r2_free.txt), conditions 1-9 = adopted list, new 10: sandbox or audit installer execution in Component B and log every installer invoked. Adopted: every install command is logged; apt names must exist in apt-cache before install (also found in the dev smoke test below).
Verdict: GO for building and dev-validating v5 and for the b6b screen; freeze only after dev validation (not done yet).
Housekeeping: the first round wrote lean_eval/eg/rv5_qwen.txt, overwriting an unrelated 22 Nov file of the same name (its qwen log was 13 bytes); the new review was moved to rv5plan_qwen.txt.

## 13 Dec 2026, Kanchay v5.1 addendum (v5/PLAN_V5_1.md) (13 Dec ~05:05 London time): adopted before any v5.1 code change and before any b6c listing
Qwen 3.8 27B: GO (rv5_1_qwen.txt). Nemotron 3.5 Super (free): GO WITH CONDITIONS (rv5_1_free.txt). Adopted:
1. screen_b6c.py, gate_b6c.py, paper_fetch.py and paper_table_v5.py are hashed (v5/PRESCREEN_B6C_HASHES.json) and committed before any b6c record is listed; no later change.
2. The 2-of-3 dev rule is a binary launch gate only; the four fixes and prompt text are fixed before the dev rerun and not changed after seeing it.
3. All b6c reporting states it covers only open-access-paper, title-discoverable R/Python packages (a paper-available stratum).
4. The all-pairs negative sweep runs on the deterministic arm first; its code and zero-false-label result are archived before any repair-arm paper-verified label counts.
5. F3 tightened: run_plan may only reorder / set cwd / set README-stated args for the default scripts; adding scripts is not allowed (removes the wrapper/duplicate risk).
Verdict: GO with conditions adopted.

## 13 Dec 2026 ~05:20, v5.1 amendment A1 (drop the DOI-relation screen filter; paper gate decides), after listing screen rows only
Prompt lean_eval/eg/prompt_v5_1_a1.txt. Nemotron 3.5 Super GO WITH CONDITIONS (rv5_1_a1_free.txt): re-hash and commit the A1 screen before further listing; archive pre-A1 rows and counts (results/SCREEN_b6c_preA1.jsonl: 1500 rows, 1209 no-paper-doi, 14 pass); gate/eligibility/targets/sweep order unchanged; disclose the change. Qwen 3.8 27B GO WITH CONDITIONS (rv5_1_a1_qwen.txt): keep language and size rules for the formerly no-DOI records; stratum disclosure; negative sweep on the deterministic arm first. All adopted. Verdict: GO.

## 13 Dec 2026 ~05:30, v5.1 amendment F1b (package-relative paths shown to the planner; absolute paths inside the run's own work dir normalized), after the first v5.1 dev rerun of 19866751
Prompt lean_eval/eg/prompt_v5_1_f1b.txt. Qwen 3.8 27B GO WITH CONDITIONS (normalization limited to the run's own work dir; other absolute paths rejected; launch gate unchanged). Nemotron 3.5 Super GO WITH CONDITIONS (stateless, same for all packages; no outcome info in what the planner sees; gate unchanged). All already true of the change; adopted. Disclosed as a post-observation change on dev.

## 13 Dec 2026 ~05:45, Kanchay v5.2 addendum (v5/PLAN_V5_2.md: G1 local packages, G2 tried set, G3 missing-input hint, gate >= 1 of 3 decided after v5.1 dev results)
Qwen 3.8 27B: GO (lean_eval/eg/rv5_2_qwen.txt). Nemotron 3.5 Super (free): GO WITH CONDITIONS (rv5_2_free.txt). Adopted:
1. The gate (>= 1 of 3 clean recoveries, zero regression on 21419250 and 15044955) is registered in this file and committed before the v5.2 dev rerun starts; only outcomes produced after that commit count (including 19866751's in-flight v5.1 run, whose result had not been seen). No further gate change.
2. G2 compares canonicalized actions (keys sorted, "why" dropped, strings stripped, names lower-cased, paths normalized), so formatting differences cannot bypass the tried set.
3. run_plan keeps F3: it must list every default script; dropping scripts is rejected.
4. The gate rationale and the b6c analysis plan (PLAN_V5, V5_1, V5_2) are frozen and hashed before any b6c deterministic result exists.
Verdict: GO with conditions adopted.

## 13 Dec 2026 ~13:35 London time, Phase D protocol (v5/PLAN_COREBENCH.md: Kanchay on the public CORE-Bench Hard test set), before any Phase D code, capsule download or run
Prompts: lean_eval/eg/prompt_corebench.txt (round 1), prompt_corebench_r2.txt (round 2, plan + adopted conditions).
- Round 1: Qwen 3.8 27B GO WITH CONDITIONS (rcb_qwen.txt: report disk-blocked tasks as not run, watch free space for the largest capsules, start R install when disk allows); Nemotron 3.5 Super (free) GO WITH CONDITIONS (rcb_free.txt: no like-for-like claim unless caps/environment match, separate column for disk-blocked tasks, vision check on train, never starve b6c, citation checker must reject substring matches outside the cited file and line, state contamination). All adopted as PLAN_COREBENCH.md section 10 before anything was built.
- Round 2: Qwen 3.8 27B GO WITH CONDITIONS, no new conditions (rcb_r2_qwen.txt); Nemotron 3.5 Super GO WITH CONDITIONS (rcb_r2_free.txt), new 8: keep ground truth encrypted at rest and decrypt only inside the scoring step. Adopted (section 10, item 8).
Verdict: GO for building Component Q and the streamer and for a train-set (dev) smoke test; NOT GO for downloading any capsule while free disk on / is below the plan's gates (b6c needs >= 6 GB). The test-set run needs a second freeze entry (hashes) in this file before it starts.

## 2026-12-13 Phase D amendment A1 + run_corebench.py (CORE-Bench Hard runner), EG round 3
Reviewers (fresh, zero-context, no free models): Qwen 3.8 27B, Claude Sonnet (claude-sonnet-5-5); Claude Haiku returned no usable text (two attempts, logged).
- Qwen 3.8 27B: GO WITH CONDITIONS (citation checker unit test with wrong citations; budget stop; sandbox no network; R from renv; 7 GB smoke gate; contamination stated). All met: selftest PASS (5/5 wrong citations rejected).
- Claude Sonnet: GO WITH CONDITIONS, 11 conditions, adopted before any test capsule download: (1) figure path validated end-to-end on >= 3 train figure tasks incl. wrong-image negative; (2) "produced" by content hash, not mtime; exclude shipped-content copies; strip stored ipynb outputs; (3) sandbox allow-list, mask /workspace (core_train.json, .gpg, ledger readable today via --ro-bind / /), installs in bwrap too; (4) atomic budget reserve under flock, failed calls ledgered at estimate, 45-task cost projection; (5) pre-register open-model-only row = zero Claude calls; arm A policy; (6) stricter checker (token equality, ordered lists, x100 only with %; reject traceback/code lines); (7) figure routing by HAL convention, fix filename regex, downscale large images; (8) diff-test HAL Hard filter port on train file lists, document symlink drops; (9) per-task old-Python / binary-R env (micromamba) built and validated on train, then up to 12 train capsules, before freeze; 1/3 smoke must not be used to claim readiness; (10) 45-min wall for all phases, infra-error column, copy evidence; (11) claims wording (Claude contamination, not-equivalent labels, cost per task).
Smoke (train, arm B): 1/3 official scorer (capsule-2916503 R text 3/3 correct; capsule-9168639 R Rmd figure 0/2: kableExtra needs FreeType headers; capsule-3497606 Python figure 0/1: needs scikit-image <= 0.18, no wheels for Python 3.13). Repair ladder diagnosed both correctly; blocker is environment, not model.
Hashes: v5/FROZEN_COREBENCH_HASHES_CANDIDATE.json (candidate only; NOT a launch freeze). Test set NOT launched.

## v5.3 (13 Dec 2026 ~14:40-15:10 London time) — PLAN_V5_3.md (R1 stdlib-shadow quarantine, R2 nested zips, R3 explicit --targets + always-saved tokens, R4 6 rounds Qwen 3.8 27B -> Claude Sonnet escalation)
Reviewers (zero context, no free models): Qwen 3.8 27B: GO (lean_eval/eg/rv5_3_qwen.txt). Claude Sonnet: GO WITH CONDITIONS, 11 conditions (lean_eval/eg/rv5_3_sonnet.txt).
New root-cause finding during review/dev: the shared install cache /work/ecc-jobs/rivendell_pkgcache/py had received the PyPI backport typing-3.7.4.3 at 12:35 London time; it shadowed stdlib typing for EVERY Python run after that (deterministic arm too: 15044955 went could-not-run under the unchanged pipeline). R1 now scans every PYTHONPATH dir (except the staged package) and quarantines only RECORD-listed stdlib-named modules (moved to .v53_quarantine, reversible, logged).
Adopted now: 1 runner subprocess env drops ANTHROPIC_API_KEY (package sandbox allowlist already excluded it); 2 repair view uses safe_zip and logs failures; 3 quarantine under flock, never fatal; 4 Anthropic request validated with logged smoke calls (thinking "between_tools"; 3000/12000-token replies had been all thinking -> empty); 5 LOG3 reset per package, tok==out guard; 9 rerun timeout 4 h, det verdict vocabulary checked ("not-runnable" with zero runs = eligible).
Adopted as held-out conditions (before any held-out v5.3 run): 7 report three columns (v5.2 det, v5.3 det, v5.3 repair) so R1/R2 gains are not credited to repair; 8 clean = no failed run AND run_plan keeps every default script (F3, unchanged), report rounds/escalations; 10 automated canary: no TARGETS number may appear in any repair prompt; dev ids (dev3/code_dev sets) are disjoint from b6c and the held-out 40; 11 same token capture/cap rule in both arms; 3b freeze v5_3 hashes before held-out; 6 remaining wiring tests (layout equivalence view vs staged tree).

### v5.3 FREEZE (13 Dec 2026 ~15:15 London time) — before any v5.3 b6c result
All 11 Sonnet EG conditions now implemented (6 earlier + canary, same token rule in both arms, wiring/refetch/layout tests, held-out three-column report, freeze).
Tests: v5_3/test_v5_3.py (typing quarantine, nested zips) and v5_3/test_v5_3_wiring.py (8 checks: patches wired, --targets refused when missing, refetch makedirs, view==stage layout x2, canary mask + end-to-end prompts with Qwen 3.8 27B and Sonnet paths, both arms use code_eval_v5_3.py) all PASS.
v5_3/FROZEN_V5_3_HASHES.json set_sha256 = c0639474d193… (27 files incl. upstream runner files and the v5.2 freeze file; v5 hashes 23/23 intact).
Gate for the b6c launch: see PLAN_V5_3.md addendum (>= 1 of 3 dev recoveries; disclosed as lowered after dev results).

## 2026-12-13 Phase D amendments A2 + A3 (CORE-Bench Hard runner), EG rounds 4-5
Reviewers (fresh, zero-context, no free models): Qwen 3.8 27B, Claude Sonnet (claude-sonnet-5-5). Verdicts in /work/corebench_work/eg_a2.json, eg_a3.json.
- Round 4 (A2: per-capsule micromamba envs on RAM tmpfs, allow-list bwrap sandbox, SHA-256 produced files, atomic budget reservation, figure second pass + negative test): Qwen GO; Sonnet GO WITH CONDITIONS -> A3 (checker tightening, blind second pass, shipped-line filter, 408/429 ledgered).
- Round 5 (A3 + train validation): Qwen GO WITH CONDITIONS, Sonnet GO WITH CONDITIONS. Both require: fix figure extraction for rendered Rmd HTML (train 9168639, 1324693 run to rc 0 but give 0 answers) before the test run; Sonnet also requires >= 12 train capsules, per-task runner hash in meta.json, freeze only after final code.
Train validation (arm B): original 3 = 2/3 (2916503 yes; 3497606 yes via Python 3.8 env, figure verified, wrong image rejected; 9168639 no); all 5 = 3/5. A rerun of 3497606 on the final A3 code did not converge (repair non-deterministic), so the blind verifier is not yet exercised end-to-end.
Decision: TEST SET NOT LAUNCHED. FROZEN_COREBENCH_HASHES.json holds candidate-2 hashes only.
Post-round-5 fixes (bug fixes on train, to be reviewed in EG round 6 before freeze): "fig" questions are also tried on printed outputs with the same citation checker (train 9168639's "fig" questions are Table 1 values in rendered HTML) and a citation naming a rendered file maps to its extracted text. 9168639 now 2/2 correct (Qwen 3.8 27B only, 0 USD). Still not launched.

## 2026-12-13 Phase D LAUNCH FREEZE (CORE-Bench Hard), EG round 6
Reviewers (fresh, zero-context, no free models): Qwen 3.8 27B: GO. Claude Sonnet (claude-sonnet-5-5): GO WITH CONDITIONS (10, all reporting/disclosure: arm A is the only open-model number; install network open; partial echo hole; budget-stop partials; no HAL-loader diff; command seeding from task prompt; per-question route reporting; no in-task disk watchdog; claims wording). Adopted as PLAN_COREBENCH.md amendment A5. Verdicts: /work/corebench_work/eg_a4.json.
Final-code train validation (runner_sha256 789c8fa41eec9c03..., 12 train capsules): capsule-3497606 converges (Python 3.8 env via fixed Opus rung + pin mapping), figure answer verified by a blind second vision pass, wrong-image negative test rejected. Full 12-capsule score in /work/corebench_work/val12/score12.json.
Launch freeze: v5/FROZEN_COREBENCH_HASHES.json set_sha256 f96c5b761750af5a5d333a4d2749b22debf5a904051b6a72b0af081a67183d86 (run_corebench.py 789c8fa41eec9c03aad9f42500e7d44979aa26b1e815d9303e54e2dfc415b910). Test run launched after this entry.

## 2026-12-13 Phase D CORE-Bench Hard test scored (amendment A6 reruns, see PLAN_COREBENCH.md)
Arm B (Qwen 3.8 27B + Claude): 1/45 tasks = 2.22%; questions 3/79. Arm A (open model only): 0/45; questions 1/79. Reruns: 9 arm-B collision errors, 9 arm-A venv errors, 1 arm-A hung download; all rerun once on frozen code before ground truth was read; no rerun became correct. Results: verify/formal/results/COREBENCH_HARD_TEST.{json,md}.


## 2026-12-14 Arm C (strong runner under the Kanchay checker), EG round 7 + FREEZE
Protocol: verify/formal/v6/PLAN_ARM_C.md (new system; arms A/B of 13 Dec unchanged). Code: v6/agent_corebench.py (provider-agnostic agent loop, claude-sonnet-5-5), v6/paper_agent.py.
Reviewers (fresh, zero-context, no free models): Qwen 3.8 27B: GO WITH CONDITIONS (5: report timeouts, audit value-writing commands on test, network limited to installs, checker discrepancies, disk). Claude Sonnet (claude-sonnet-5-5): GO WITH CONDITIONS (8). Verdicts: /work/corebench_work/eg_c7.json.
Adopted as PLAN_ARM_C.md amendment C1 (network blocklist + URL audit, fabrication audit with code diffs, look-only logs not evidence, checker configuration stated honestly + own-answer ablation, frozen state + infra-rerun rule, OAI provider fail-closed, paper-check token pool from written files only, reporting rules). Not adopted: egress proxy (unavailable; audit instead), dedicated ledger, 2-seed variance.
Train/dev (core_train.json only): 14/17 tasks correct on the official scorer (pre-amendment code); unit test v6/test_arm_c.py PASS (fabrication flags, evidence naming, sandbox canary).
Freeze: v6/FROZEN_ARM_C_HASHES.json set_sha256 d55a819a654fdf3cd90be0971070a620b556f98009e0c9c94d6c02688034d2ba. Test run (45 capsules, 4 lanes) launched after this entry.


## 2026-12-14 Arm C CORE-Bench Hard test scored (once, 11:37 London time)
29/45 tasks = 64.4% (Wilson 49.8-76.8%), questions 48/79; 24/33 excluding 12 audit-flagged capsules; 0 infra errors, 0 reruns. Results: results/COREBENCH_HARD_ARM_C.{md,json}. Amendments C2 (paper unpack bug, 12683542 rerun once) and C3 (lane-0 tail split) in v6/PLAN_ARM_C.md.
