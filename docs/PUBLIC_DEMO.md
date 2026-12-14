# Yachaywasi demo: an automatic check of one published paper

*Standalone write-up of results. No source code is included. Draft for possible public sharing; not published.*

## What the tool does (high level)
You give it a paper PDF and, optionally, the authors' replication package. It returns one report with three parts:
1. **Math check.** It finds the formal statements (propositions, theorems). An open AI model translates each into
   a computer-algebra check, and where possible into a machine-checked proof in Lean 4 with Mathlib. Each statement
   is marked verified, not falsified, failed or not formalisable.
2. **Code check.** It reruns the authors' package in a clean sandbox. Every number it regenerates is compared
   with the outputs the authors shipped, to a relative tolerance of 1e-6, and the numbers are looked up in the
   paper's text. The verdict is reproduced, partial, failed or not runnable. Proprietary software (Stata, MATLAB)
   is flagged rather than run.
3. **AI opinion (uncalibrated).** Several free, open models read an anonymised copy (no author names,
   affiliations or links). Each gives 1-5 scores for importance, novelty and method fit, its key risks, and
   probabilities for questions that can be settled later (e.g. "does the headline result reproduce?"). These are
   **labelled opinions, not calibrated forecasts**. Accuracy is claimed only for the code rerun and the maths
   checks. Every call is timestamped and hashed in an append-only ledger so the models can be Brier-scored later
   against outcomes (and compared with human referees) — that ledger does not make today's free-model numbers
   trustworthy forecasts.

## Demo: *Measuring Markets for Network Goods*
Public PDF and a public R replication package (Zenodo, DOI 10.5281/zenodo.21419250).

| Check | Result |
|---|---|
| Code | **Reproduced.** All four modules ran in 90 s. 492 regenerated numbers (appendix tables A1-A8, the sample table, three scalar files) match the authors' outputs, with 0 mismatches. |
| Math | **Not formalisable.** One formal statement (Proposition 1); the small local model could not state it formally, so nothing was proved either way. |
| AI opinion | Two local open models. Mean P(headline reproduces) 0.8, P(robust) 0.8, P(proof gap) 0.1. Uncalibrated opinion only (not a product accuracy claim). The top-journal question was already settled (the paper is published), so it is not a fair scoring case either. |

## Caveats
- "Reproduced" means the package regenerates its own shipped outputs exactly, and those numbers appear in the
  paper. It does not validate the identification strategy or the ideas.
- A failed or partial result means "we could not reproduce it in this environment", never misconduct.
- **Public claim (owner decision 5 Nov 2026):** AI scores are **opinion**, not calibrated forecasts. Product
  accuracy is claimed **only** for code rerun and maths checks. Free-model probabilities stay on the page as
  labelled opinion and may later be Brier-scored; they are not a forecast product.
- The surrounding review platform is a local prototype on `127.0.0.1`: payments and identity are stubs, and it is
  not live. Invite-only cloud pilot is approved as a later step only (see `docs/OWNER_DECISIONS.md`).

## Full demo report: mm.pdf

PDF SHA-256 `b4501e5f1ccf8690…`, run 2026-11-04.

Verdicts are mechanical checks, not judgements of the ideas. Humans judge the ideas.

### A. Math check

Model: `ollama:qwen2.5-coder:7b-instruct` (free, blinded prompts). Statements found: 1. Summary: {'verified': 0, 'not-falsified': 0, 'failed': 0, 'not-formalisable': 1}.

| Statement | sympy | Lean | Overall |
|---|---|---|---|
| Proposition 1 | not-formalisable | not-formalisable | **not-formalisable** |

Status key: verified = sympy simplification or compiled Lean proof; not-falsified = no counterexample in random sampling (not a proof); failed = counterexample or no compiling proof; not-formalisable = no explicit claim the tools can state. A Lean 'verified' only proves the statement the model wrote; check it matches the paper.

### B. Code check

**Verdict: reproduced**

Languages: {'R': 20, 'Python': 1}. Entry: shell. Wall time: 90 s. README mentions restricted data: False.

Numbers compared with the authors' shipped outputs: 492, mismatches: 0 (match share 1.0).

| Output | numbers (shipped / rerun) | mismatches | decimals found in paper PDF |
|---|---|---|---|
| 1_tiktok_deactivation/output/statistics/scalar_statistics.tex | 94 / 94 | 0 | 53 of 60 |
| 1_tiktok_deactivation/output/tables/table_a1.tex | 25 / 25 | 0 | 20 of 21 |
| 1_tiktok_deactivation/output/tables/table_a2.tex | 34 / 34 | 0 | 28 of 28 |
| 1_tiktok_deactivation/output/tables/table_a3.tex | 25 / 25 | 0 | 20 of 21 |
| 1_tiktok_deactivation/output/tables/table_a4.tex | 17 / 17 | 0 | 14 of 14 |
| 1_tiktok_deactivation/output/tables/table_a5.tex | 17 / 17 | 0 | 14 of 14 |
| 1_tiktok_deactivation/output/tables/table_a6.tex | 17 / 17 | 0 | 13 of 14 |
| 1_tiktok_deactivation/output/tables/table_a7.tex | 17 / 17 | 0 | 13 of 14 |
| 1_tiktok_deactivation/output/tables/table_a8.tex | 47 / 47 | 0 | 36 of 36 |
| 1_tiktok_deactivation/output/tables/table_sample.tex | 43 / 43 | 0 | 39 of 39 |
| 2_collective_time_limit/output/nomo_scalars.tex | 78 / 78 | 0 | 31 of 38 |
| 4_mechanism/output/statistics/mechanism_scalars.tex | 78 / 78 | 0 | 32 of 53 |
| 2_collective_time_limit/output/unused/csv/all_apps_by_category.csv (new) | 0 / 20 | 0 | 0 of 0 |
| 2_collective_time_limit/output/unused/csv/app_counts_by_category.csv (new) | 0 / 6 | 0 | 0 of 0 |
| 2_collective_time_limit/output/unused/csv/first_differences.csv (new) | 0 / 28 | 0 | 0 of 28 |
| 2_collective_time_limit/output/unused/tables/communication_apps.tex (new) | 0 / 50 | 0 | 23 of 32 |
| 2_collective_time_limit/output/unused/tables/deactivated_apps.tex (new) | 0 / 18 | 0 | 1 of 8 |
| 2_collective_time_limit/output/unused/tables/other_apps.tex (new) | 0 / 50 | 0 | 24 of 32 |
| 2_collective_time_limit/output/unused/tables/social_apps.tex (new) | 0 / 50 | 0 | 19 of 32 |

Verdict key: reproduced = every regenerated number equals the shipped output (rtol 1e-6) and all runs succeeded; partial = >= 90% match or some runs failed; failed = < 90% match; not-runnable = proprietary software, missing data or no entry point. 'Decimals found in paper PDF' is a supporting check that the shipped outputs are the numbers printed in the paper.

### C. AI opinion (blinded, free models; uncalibrated opinions, not forecasts)

| Referee | importance | novelty | method fit | p_headline_reproduces | p_headline_robust | p_proof_gap | p_top_journal |
|---|---|---|---|---|---|---|---|
| model:ollama:qwen2.5-coder:7b-instruct | 4 | 3 | 4 | 0.8 | 0.7 | 0.1 | 0.6 |
| model:ollama:llama3.2:3b-orig | 5 | 4 | 5 | 0.8 | 0.9 | 0.1 | 0.2 |
| **mean** | | | | 0.8 | 0.8 | 0.1 | 0.4 |
- model:ollama:qwen2.5-coder:7b-instruct key risks: network effects; individual-level substitution; market definition
- model:ollama:llama3.2:3b-orig key risks: Methodological limitations; Generalizability to other contexts; Interpretability of results

Questions: `p_headline_reproduces`: An independent team reruns the authors' code and data: probability the headline estimate is reproduced within rounding. `p_headline_robust`: Probability the headline result keeps its sign and significance under reasonable alternative specifications. `p_proof_gap`: Probability that at least one formal proposition/theorem has a substantive gap or error (0.0 if the paper has none). `p_top_journal`: Probability this paper is (or will be) published in a top-5 economics journal.

Each call is in an append-only ledger with a UTC timestamp and SHA-256 hashes; scored later with a Brier score. Unparseable answers are recorded as null.
