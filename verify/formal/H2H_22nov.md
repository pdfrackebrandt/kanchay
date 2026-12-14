# Head-to-head with published open-source competitors (dev only, 22 Nov 2026)

Rule: competitors run unmodified, with only their model and Lean backends swapped to the same free models we use (Qwen 3.8 27B on the local endpoint, our sandboxed Lean REPL), and their output is scored with our frozen gates. Held-out batch 3 is not touched until a version is frozen; then ours and the competitor run on it together.

## Licences and runnability

| Competitor | Repo | Licence | Reuse | Runs CPU-only with free models? |
|---|---|---|---|---|
| DSR (decompose, structure, repair; arXiv 2604.19000) | github.com/XiaoyangLiu-sjtu/DSR | Apache-2.0 | Code in third_party/DSR | Partly: API path and global compiler-feedback repair run; the fine-tuned structurer and local-repair models need GPUs |
| lean-lsp-mcp | github.com/oOo0oOo/lean-lsp-mcp | MIT | Idea (premise-search services) | Tooling only, not an end-to-end formalizer |
| LeanSearch-v2 | github.com/frenzymath/LeanSearch-v2 | Apache-2.0 | Public API called | Yes (free API) |
| Loogle | github.com/nomeata/loogle | Apache-2.0 | Public API called | Yes (free API) |
| lean4-skills | github.com/cameronfreer/lean4-skills | MIT | Idea (error-class hints) | No: needs a proprietary coding agent |
| Round-trip repair (arXiv 2604.25031) | github.com/daneshvar-amrollahi/roundtrip-autoformalization | MIT | None | Not applicable: SMT for legal rules, not Lean |
| Sage (arXiv 2609.35790) | no code found | n/a | None | n/a |
| SocSci-Repro-Bench (also arXiv 2606.11447) | github.com/malizad/SocSci-Repro-Bench | CC BY 4.0 | Read-only reference | Benchmark only; agents were proprietary |
| REPRO-Bench | github.com/uiuc-kang-lab/REPRO-Bench | none | Read-only reference | Benchmark only |
| ResearchEnvBench | github.com/No-518/ResearchEnvBench | MIT | Idea (error-driven env setup) | No: Docker plus proprietary agent backends |
| EnvBench | github.com/JetBrains-Research/EnvBench | MIT | Idea (error-driven env setup) | No: Docker, root, Python/JVM only |
| PaperBench | github.com/openai/frontier-evals | MIT | None | No: Docker plus proprietary models |

Code track: no published replication agent runs here (all need Docker and/or proprietary agents), so there is no code head-to-head. This is reported as not runnable rather than approximated.

## Lean track, dev (Lean dev 25 claims + dev2 25 claims)

Competitor: DSR, API path ("qwen" end-to-end config) plus 4 turns of global compiler-feedback repair, with the claim statement as input. Scored with the frozen formal-v2 gate and prover budget (verify/formal/h2h/score_lean.py), with no extra retries.

## Pre-declared metrics (written 22 Nov, about 16:40 GMT, before any v4 or baseline score was read)
- Lean, per claim: compiled (statement elaborates), non-vacuous (frozen vacuity check), faithful (frozen gate), proved, disproved, false verified (proved or disproved but unfaithful on hand audit). Reported as counts with Wilson 95% intervals on the 50 dev claims, paired per claim.
- "Worse": any of compiled, non-vacuous, faithful, proved or disproved is lower by at least 1 claim, or false verified is above 0.
- Code, per package: replicated / partial / failed / could-not-run. The one-shot outcome is the headline; the env-repaired outcome is a separate tier with the installed package versions. "Worse": any package moves down the outcome order in either tier.
- Budget per arm: number of LLM calls by role and model, and prover attempts.
- Paid fallback: Haiku calls and spend, by role, from the shared ledger.

## Pre-declared "clearly better" for v5 (written 22 Nov, about 17:20 GMT, before any v5 claim finished)
v5 is "clearly better" than a comparator (v2, v3, v4, DSR) if all of the following hold on the 50 dev claims:
- faithful (frozen gate plus the binding audit) is higher by at least 3 claims, with exact paired McNemar p < 0.05 against each comparator; with four comparators this is Bonferroni-corrected to p < 0.0125;
- no other pre-declared metric is worse (rule above);
- 0 false verified on the hand audit of every faithful statement. The audit is blind to version and also covers a fixed sample of 10 gate-rejected compiled statements, to measure false negatives.
Haiku refusals (budget) or failures count as unstated and are reported by cause. The model id is pinned in the freeze (claude-haiku-5-5; default sampling, since the API rejects a temperature setting).
Held-out for any freeze: batch 3 (November 2026 econ.TH papers), frozen at 6edc39594 before any v5 result.

Gate availability (added 22 Nov, about 17:40 GMT, before any v5 claim finished): a claim whose back-translator, judge or auditor was unavailable is "not faithful" (fail closed) in the headline. It is counted separately as "gate unavailable" and, for every arm alike, the gate alone is rerun once on that unchanged statement at the end; that rerun is reported as a second line, never merged into the headline.

## Addendum: v5s arm (written 22 Nov, about 18:12 GMT, before any v5s claim was run or scored)
v5s is v5 with claude-sonnet-5-5 (pinned) as formalizer and decomposer, including the compile-repair and critic-guided restatement loops; the gate, critic, auditors and prover are those of v5 (no Claude). Owner approval: 22 Nov 18:07 GMT. Hard budget for the v5s dev run: $25 (the run stops when the next call would pass it; unfinished claims count as unstated).
Updated decision rule: each of v5 and v5s is compared with v2, v3, v4 and DSR, which is 8 tests, so Bonferroni gives exact paired McNemar p < 0.00625 on faithful, plus at least +3 faithful, no pre-declared metric worse, and 0 false verified on the blind hand audit. If both pass, the arm with more faithful claims is frozen; on a tie, the cheaper one (v5). The v5 against v5s comparison is reported as descriptive only. The earlier v5-only threshold (p < 0.0125) is replaced by this one.

## Addendum: v6 / v6s candidates (written 23 Nov, about 01:55 GMT, before any v6 or v6s claim was run)
v6 is v5 and v6s is v5s, plus the paper's setup context for the translator only (definition, assumption and notation environments and the model or setup section, up to 16,000 characters, chosen by a fixed rule that does not depend on the claim). The gate is unchanged and judges against the local excerpt only.
Step 1 (exploratory, reported as such and never used for a freeze decision): rerun only the dev claims each translator declined as NOT_FORMALISABLE (v5: 2; v5s: 13 of the first 45). Report declines and faithfulness among attempted claims separately.
Step 2 (decision): a v6 or v6s freeze needs a full 50-claim dev arm, judged by the same rule as v5/v5s, with Bonferroni over every arm-against-comparator test run (v5, v5s, v6, v6s against v2, v3, v4 and DSR: 16 tests, so p < 0.003125).
The hand audit also reports, for each faithful statement, any notion defined in the Lean preamble that does not appear in the judges' local excerpt (a mechanical scan of the definition names).

## v7 addendum (pre-registered 23 Nov, about 02:44 GMT, before any v7 output exists)
Arm v7 = formalize_v7.py: formal-v6 (setup context, claude-haiku-5-5 writer) plus an audit-feedback repair loop (up to 3 rounds; the full gate is rerun fresh every round; the binding auditor of each round is drawn from the pool with a seed from claim and round; objections from the judges and the binding auditor are fed back without model names). A pass additionally needs a second independent audit by a pool family that judged, audited and objected nowhere in that claim, and the local Qwen 3.8 27B audit; neither is ever fed back. Claude never grades.
Decision rule: unchanged in form. Tests counted so far: v5, v5s, v6, v6s and v7, each against v2, v3, v4 and DSR, so 20 tests and Bonferroni gives exact paired McNemar p < 0.0025 on hand-audit faithful. With no discordant pair in the comparator's favour this needs at least 10 faithful claims more than each comparator. Also: at least +3 faithful, no pre-declared metric worse (compiled, non-vacuous, audit-faithful, proved, disproved), 0 false verified on the blind hand audit of every faithful statement plus 10 sampled rejected statements; denominator 50 (intention to treat).
Reported besides the rule: faithful at round 0 (before any feedback, so the gain from feedback is visible), rounds needed per pass, the second audit's verdicts and models, the number of claims that failed closed for lack of an independent auditor, and v7 against v5 (its parent) as a secondary comparison.
Gate-unavailable claims (no verdict from a required audit) are rerun gate-only on the same final statement when the pool answers, and reported on a separate line; they never get extra repair rounds.
Review conditions adopted (EG_LOG.md, v7 round): only passes of the final gate count (second audit and Qwen audit included); a stricter gate can only remove passes, so the comparators' counts (0 faithful each) are not raised by it; the hand audit is blind to the arm and also checks that a repaired statement is no weaker than the claim (every hypothesis and quantifier range kept); the number of distinct binding-auditor models actually used is reported, and if it is one the rounds are not called independent draws; results are dev-only and provisional until a frozen held-out run. Deviation, 23 Nov 03:30 GMT: attempt 1 discarded after 2 claims (both failed closed for a missing judge verdict); judge-availability retries added (EG_LOG.md) before any pass was seen; passes are also reported split by whether a judge retry was needed. Attempt 2 code sha256 prefix 0336149d7c7c2325. Attempt 1 formalize_v7.py sha256 prefix 34fe0dcf91ee079a at registration.

## Dev results (50 claims; 23 Nov, about 02:35 GMT)
Counts with Wilson 95% upper bound 0.071 for 0/50. "Both judges" = back-translation and direct judges both said FAITHFUL; "audit" = binding audit confirmed (headline run, or the pre-declared gate rerun with h2h/reliable_audit.py).

| Arm | Compiled | Non-vacuous | Both judges | Audit-confirmed faithful | Hand-audit faithful | Proved | Disproved | Declined (NOT_FORMALISABLE) |
|---|---|---|---|---|---|---|---|---|
| v2 (local 27B) | 35 | 27 | 0 | 0 | 0 | 0 | 0 | n/a |
| v3 (local 27B) | 27 | 21 | 0 | 0 | 0 | 0 | 0 | n/a |
| DSR (API path, local 27B) | 21 | 5 | 0 | 0 | 0 | 0 | 0 | n/a |
| v4 (5 claims, paused) | 4 | 1 | 0 | 0 | 0 | 0 | 0 | n/a |
| v5 (Haiku translator) | 48 | 48 | 3 | 0 | 0 | 0 | 0 | 2 |
| v5s (Sonnet translator) | 34 | 34 | 6 | 0 | 0 | 0 | 0 | 13 |

Reliable-audit verdicts on the both-judges statements: v5 3/3 not confirmed (ERNIE DIVERGE: missing hypothesis such as "f is a CS-value", quantifier scope over all games, additivity over all indices); v5s 6/6 not confirmed (final, 23 Nov about 02:40 GMT): 2609.04068v1 Lemma 3 DIVERGE (added positivity hypothesis), 2609.03439v1 Observation 1 rejected by the Qwen audit, 2609.02773v1 Claim 2 failed closed after 56 tries over the pool (gate-unavailable; rerun gate-only under the pre-declared rule), and the three dev statements DIVERGE.
False verified: 0 for every arm (nothing proved or disproved).
Rule verdict: no arm is "clearly better" (faithful is 0 everywhere; at least +3 is needed), so nothing is frozen and held-out batch 3 is not launched. Pareto against v2: v5 is better on compiled, non-vacuous and both-judges and equal elsewhere; v5s is worse on compiled (34 against 35, because it declines more claims).
Spend for these runs (shared ledger): Haiku $0.41 over 197 calls; Sonnet $4.27 over 135 calls (v5s $3.66; v6s exploratory $0.28 so far).

RESULTS_PENDING
