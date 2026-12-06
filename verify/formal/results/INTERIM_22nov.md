# INTERIM held-out results (22 Nov 2026, 14:25 GMT)

INTERIM: some held-out runs are still going. Every number below comes from frozen result files that were already finished at the stamp time. Intervals are Wilson 95%. The local model is Qwen 3.8 27B.

## Lean track (claims; outcome counts with Wilson 95% intervals)

| Lean run | Papers scored (pending) | Claims attempted | Proved | Disproved | Could-not-prove | Could-not-state | Faithful statements | Proofs rejected as unfaithful |
|---|---|---|---|---|---|---|---|---|
| v1, batch 1 | 12 (0) | 54/54 | 0 (0–7%) | 0 (0–7%) | 0 (0–7%) | 54 (93–100%) | 0 (0–7%) | 13 |
| v2, batch 1 | 12 (0) | 54/54 | 0 (0–7%) | 0 (0–7%) | 1 (0–10%) | 53 (90–100%) | 1 (0–10%) | 11 (1-attempt probe) |
| v2, batch 2 | 27 (3) | 126/126 | 0 (0–3%) | 0 (0–3%) | 1 (0–4%) | 125 (96–100%) | 1 (0–4%) | 29 (1-attempt probe) |
| v2, pooled | 39 (3) | 180/180 | 0 (0–2%) | 0 (0–2%) | 2 (0–4%) | 178 (96–100%) | 2 (0–4%) | 40 (1-attempt probe) |

Lean funnel (one denominator: all scored claims):

| Lean run | Claims | Statement compiled | Vacuous | Judged unfaithful | Faithful | Could-not-state reasons |
|---|---|---|---|---|---|---|
| v1, b1 | 54 | 23 | 7 | 16 | 0 | did not elaborate 31; judged unfaithful 16; vacuous 7 |
| v2, b1 | 54 | 22 | 6 | 15 | 1 | did not elaborate 32; judged unfaithful 15; vacuous 6 |
| v2, b2 | 126 | 78 | 21 | 56 | 1 | declined by model 1; did not elaborate 47; judged unfaithful 56; vacuous 21 |
| v2, pooled | 180 | 100 | 27 | 71 | 2 | declined by model 1; did not elaborate 79; judged unfaithful 71; vacuous 27 |

## Code track, headline: public-data subset (packages)

| Code run | Packages | Replicated | Partial | Failed | Could-not-run | Excluded (private/proprietary data) | Pending |
|---|---|---|---|---|---|---|---|
| v1, batch 1 | 8 | 0 (0–32%) | 1 (2–47%) | 0 (0–32%) | 7 (53–98%) | 4 | 0 |
| v2, batch 1 | 8 | 0 (0–32%) | 3 (14–69%) | 0 (0–32%) | 5 (31–86%) | 4 | 0 |
| v2, batch 1 without 23195869 | 8 | 0 (0–32%) | 3 (14–69%) | 0 (0–32%) | 5 (31–86%) | 3 | 0 |
| v1, batch 2 | 21 | 0 (0–16%) | 6 (14–50%) | 1 (1–23%) | 14 (45–83%) | 12 | 1 |
| v2, batch 2 | 19 | 0 (0–17%) | 4 (8–43%) | 1 (1–25%) | 14 (51–88%) | 10 | 5 |
| v1, pooled | 29 | 0 (0–12%) | 7 (12–42%) | 1 (1–17%) | 21 (54–85%) | 16 | 1 |
| v2, pooled | 27 | 0 (0–12%) | 7 (13–45%) | 1 (1–18%) | 19 (52–84%) | 14 | 5 |
| v2, pooled without 23195869 | 27 | 0 (0–12%) | 7 (13–45%) | 1 (1–18%) | 19 (52–84%) | 13 | 5 |

## Code track, all packages

| Code run | Packages | Replicated | Partial | Failed | Could-not-run | Excluded (private/proprietary data) | Pending |
|---|---|---|---|---|---|---|---|
| v1, batch 1 | 12 | 0 (0–24%) | 1 (2–35%) | 0 (0–24%) | 11 (65–98%) | - | 0 |
| v2, batch 1 | 12 | 1 (2–35%) | 3 (9–53%) | 0 (0–24%) | 8 (39–86%) | - | 0 |
| v2, batch 1 without 23195869 | 11 | 0 (0–26%) | 3 (10–57%) | 0 (0–26%) | 8 (43–90%) | - | 0 |
| v1, batch 2 | 33 | 0 (0–10%) | 7 (11–38%) | 1 (0–15%) | 25 (59–87%) | - | 1 |
| v2, batch 2 | 29 | 0 (0–12%) | 5 (8–34%) | 1 (1–17%) | 23 (62–90%) | - | 5 |
| v1, pooled | 45 | 0 (0–8%) | 8 (9–31%) | 1 (0–12%) | 36 (66–89%) | - | 1 |
| v2, pooled | 41 | 1 (0–13%) | 8 (10–34%) | 1 (0–13%) | 31 (61–86%) | - | 5 |
| v2, pooled without 23195869 | 40 | 0 (0–9%) | 8 (10–35%) | 1 (0–13%) | 31 (62–88%) | - | 5 |

## Disclosures and notes (INTERIM)

- **Held-out sizes.** Lean: batch 1 has 12 papers / 54 claims; batch 2 has 30 papers / 141 claims. Code: batch 1 has 12 packages; batch 2 has 34. Each batch was frozen and hashed before it was scored. Dev was never mixed in.
- **Pending at the stamp time.**
  - Lean v2 batch 2: 3 papers (2610.19496v1, 2610.19516v1, 2610.20125v1; 15 claims), still running.
  - Code v1 batch 2: 1 package (21358842).
  - Code v2 batch 2: 5 packages (22108378, 21527658, 21522732, 21070344, 21358842).
- **Lean coverage.** Every claim in every scored paper was attempted (180/180 under v2, 54/54 under v1). "Could-not-state" is an outcome, not a skip.
- **Lean v1 batch 1, infrastructure rerun.** One claim (2610.05253v1 Lemma 1) first ended in a pipeline error: the Lean checker process died with a broken pipe. That is an infrastructure failure, not a paper failure. It was rerun once under frozen v1, and the rerun result (could-not-state, judged unfaithful) is the one counted.
- **Unfaithful proofs.**
  - v1 makes a full proof attempt on every compiled statement. 13 compiled proofs and 1 compiled disproof were rejected by the faithfulness gate, most of them on vacuous statements.
  - v2 runs the gate before the prover and gives a gate-rejected statement a single proof attempt. Its counts (11 in batch 1, 29 in batch 2) are therefore lower bounds.
  - No proof of a gate-rejected statement is counted as proved.
- **The two faithful statements under v2** are 2610.05253v1 Proposition 1 and 2610.11851v1 Theorem 1. Neither was proved or disproved (could-not-prove).
- **Public-data eligibility rule** (`v2/eligibility.py`; per-package result in `ELIGIBILITY_22nov.json`).
  - The rule was written down and run at 14:13 GMT on 22 Nov, before any outcome was tabulated by eligibility. Some per-package outcomes had already been seen while monitoring the runs.
  - A package is excluded as private or proprietary data when any README file in it matches the frozen pipeline's restricted-data regex (confidential / restricted access / cannot be shared or redistributed / not (publicly) available). The regex is extended with: proprietary, WRDS, CRSP, Compustat, Bloomberg, Datastream, data use agreement, licence agreement, "must be purchased/requested/obtained from".
  - This is a crude keyword rule. For example, "proprietary" can refer to software. No human checked it.
  - Excluded: 17 of 46 packages (4 in batch 1, 13 in batch 2): 7686525, 7690023, 8192998, 10020030, 13759561, 14692294, 17711688, 18939177, 20442708, 20598953, 21070344, 21358842, 22108378, 22788559, 23195869, 24111758, 24317267.
- **Contamination.**
  - The v2 fix for overflow on huge exponents was prompted by a batch-1 v1 crash on 23195869, not by dev. Under v2 that package replicates (12193 of 12193 regenerated numbers match the shipped outputs).
  - The rows "without 23195869" drop it. It is also excluded from the public-data subset by the eligibility rule, so the headline is unaffected either way.
  - Batch 2 is uncontaminated.
- **22108378.**
  - The frozen per-record compare stalled on a very large regenerated CSV (a quadratic sequence match). An external per-record limit was added as an operations harness only; frozen files are unchanged.
  - Under v1 the record later completed normally after about 3.6 h (partial, match share 0.9993). It was not a harness timeout.
  - Under v2 it is still pending. If it hits the harness limit, it will be reported as a harness timeout, not as a paper result.
  - It is excluded from the public-data headline by the eligibility rule.
- **20442708, ENOSPC.**
  - Under v2, batch 1, this package could not run, and the log includes a disk-full error while a GPU library was being installed. That is an infrastructure failure.
  - A rerun under frozen v2 has started, with a disk guard that stops it if free space drops below 4 GB. Its result will replace the current one.
  - The v1 result (could-not-run: symlink in zip, no entry point) is unaffected.
  - The package is excluded from the public-data headline.
- **Code v2 entry points chosen from the README** (stratum `llm_readme`, picked by the local model): 22819480, 18763475, 18939177, 14171433.
- **Paper-table match.** No package reached the "matches the paper" threshold: at least 10 decimals found, 80% of them matching, p < 0.001. All "replicated" and "partial" calls are against the shipped outputs.
- **Not done yet:** judge calibration on dev (planted mutants) and a dev rerun under the exact frozen v2 settings.
- **20442708 rerun status (14:30 GMT):** the disk guard stopped the rerun at 14:16 GMT, when free disk fell to 3 GB. It is still recorded as an infrastructure failure and will be rerun once at least 5 GB is free.
