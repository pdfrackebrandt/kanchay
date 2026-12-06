# FINAL held-out results, frozen v2 (22 Nov 2026, 21:30 GMT)

All held-out runs for frozen v2 are finished: code batch 1 (12 packages) and batch 2 (34), Lean batch 1 (54 claims) and batch 2 (141). Every number comes from the frozen result files, scored by `v2/final.py`, which reuses `v2/interim.py`. Intervals are Wilson 95%. The local model is Qwen 3.8 27B.

## Headline

- Code v2, public-data subset, pooled (n=29): replicated 0 (0–12%), partial 8 (15–46%), failed 1 (1–17%), could-not-run 20 (51–83%). v1 on the same packages: replicated 0 (0–12%), partial 7 (12–42%).
- Code v2, batch 2 only, public data (n=21): replicated 0 (0–16%), partial 5 (11–45%), could-not-run 15 (50–86%).
- Code v2, all packages, pooled (n=46): replicated 1 (0–11%; it is 23195869, contaminated and not public-data), partial 10 (12–36%), could-not-run 34 (60–84%).
- No package matched the paper's own numbers (the paper-table threshold). Every replicated or partial call is against the shipped outputs.
- Lean v2 pooled (195 claims): proved 0, disproved 0, could-not-prove 2, could-not-state 193; faithful statements 2 (0–4%).

## Lean track

| Lean run | Papers scored (pending) | Claims attempted | Proved | Disproved | Could-not-prove | Could-not-state | Faithful statements | Proofs rejected as unfaithful |
|---|---|---|---|---|---|---|---|---|
| v1, batch 1 | 12 (0) | 54/54 | 0 (0–7%) | 0 (0–7%) | 0 (0–7%) | 54 (93–100%) | 0 (0–7%) | 13 |
| v2, batch 1 | 12 (0) | 54/54 | 0 (0–7%) | 0 (0–7%) | 1 (0–10%) | 53 (90–100%) | 1 (0–10%) | 11 (1-attempt probe) |
| v2, batch 2 | 30 (0) | 141/141 | 0 (0–3%) | 0 (0–3%) | 1 (0–4%) | 140 (96–100%) | 1 (0–4%) | 30 (1-attempt probe) |
| v2, pooled | 42 (0) | 195/195 | 0 (0–2%) | 0 (0–2%) | 2 (0–4%) | 193 (96–100%) | 2 (0–4%) | 41 (1-attempt probe) |

Lean funnel:

| Lean run | Claims | Statement compiled | Vacuous | Judged unfaithful | Faithful | Could-not-state reasons |
|---|---|---|---|---|---|---|
| v1, b1 | 54 | 23 | 7 | 16 | 0 | did not elaborate 31; judged unfaithful 16; vacuous 7 |
| v2, b1 | 54 | 22 | 6 | 15 | 1 | did not elaborate 32; judged unfaithful 15; vacuous 6 |
| v2, b2 | 141 | 87 | 22 | 64 | 1 | declined by model 1; did not elaborate 53; judged unfaithful 64; vacuous 22 |
| v2, pooled | 195 | 109 | 28 | 79 | 2 | declined by model 1; did not elaborate 85; judged unfaithful 79; vacuous 28 |

## Code track, headline: public-data subset

| Code run | Packages | Replicated | Partial | Failed | Could-not-run | Excluded (private/proprietary data) | Pending |
|---|---|---|---|---|---|---|---|
| v1, batch 1 | 8 | 0 (0–32%) | 1 (2–47%) | 0 (0–32%) | 7 (53–98%) | 4 | 0 |
| v2, batch 1 | 8 | 0 (0–32%) | 3 (14–69%) | 0 (0–32%) | 5 (31–86%) | 4 | 0 |
| v2, batch 1 without 23195869 | 8 | 0 (0–32%) | 3 (14–69%) | 0 (0–32%) | 5 (31–86%) | 3 | 0 |
| v1, batch 2 | 21 | 0 (0–16%) | 6 (14–50%) | 1 (1–23%) | 14 (45–83%) | 13 | 0 |
| v2, batch 2 | 21 | 0 (0–16%) | 5 (11–45%) | 1 (1–23%) | 15 (50–86%) | 13 | 0 |
| v1, pooled | 29 | 0 (0–12%) | 7 (12–42%) | 1 (1–17%) | 21 (54–85%) | 17 | 0 |
| v2, pooled | 29 | 0 (0–12%) | 8 (15–46%) | 1 (1–17%) | 20 (51–83%) | 17 | 0 |
| v2, pooled without 23195869 | 29 | 0 (0–12%) | 8 (15–46%) | 1 (1–17%) | 20 (51–83%) | 16 | 0 |

## Code track, all packages

| Code run | Packages | Replicated | Partial | Failed | Could-not-run | Excluded (private/proprietary data) | Pending |
|---|---|---|---|---|---|---|---|
| v1, batch 1 | 12 | 0 (0–24%) | 1 (2–35%) | 0 (0–24%) | 11 (65–98%) | - | 0 |
| v2, batch 1 | 12 | 1 (2–35%) | 3 (9–53%) | 0 (0–24%) | 8 (39–86%) | - | 0 |
| v2, batch 1 without 23195869 | 11 | 0 (0–26%) | 3 (10–57%) | 0 (0–26%) | 8 (43–90%) | - | 0 |
| v1, batch 2 | 34 | 0 (0–10%) | 7 (10–37%) | 1 (0–15%) | 26 (60–88%) | - | 0 |
| v2, batch 2 | 34 | 0 (0–10%) | 7 (10–37%) | 1 (0–15%) | 26 (60–88%) | - | 0 |
| v1, pooled | 46 | 0 (0–8%) | 8 (9–31%) | 1 (0–11%) | 37 (67–89%) | - | 0 |
| v2, pooled | 46 | 1 (0–11%) | 10 (12–36%) | 1 (0–11%) | 34 (60–84%) | - | 0 |
| v2, pooled without 23195869 | 45 | 0 (0–8%) | 10 (12–36%) | 1 (0–12%) | 34 (61–86%) | - | 0 |

## Code funnel

'Partial' includes packages that ran but had no shipped outputs to compare (0 numbers compared).

| Code run | Subset | Packages | Produced comparable output | Numbers compared > 0 | Replicated or partial | Replicated | Matches paper |
|---|---|---|---|---|---|---|---|
| v1, b2 | public data subset | 21 | 7 | 5 | 6 | 0 | 0 |
| v1, b2 | all packages | 34 | 8 | 6 | 7 | 0 | 0 |
| v2, b2 | public data subset | 21 | 6 | 5 | 5 | 0 | 0 |
| v2, b2 | all packages | 34 | 8 | 7 | 7 | 0 | 0 |
| v1, pooled | public data subset | 29 | 8 | 5 | 7 | 0 | 0 |
| v1, pooled | all packages | 46 | 9 | 6 | 8 | 0 | 0 |
| v2, pooled | public data subset | 29 | 9 | 5 | 8 | 0 | 0 |
| v2, pooled | all packages | 46 | 12 | 8 | 11 | 1 | 0 |

## Packages whose outcome differs between v1 and v2

| Batch | Package | v1 | v2 | Public data |
|---|---|---|---|---|
| b1 | 23195869 | could-not-run | replicated | no |
| b1 | 22819480 | could-not-run | partial | yes |
| b1 | 18763475 | could-not-run | partial | yes |
| b2 | 14692294 | could-not-run | partial | no |
| b2 | 14792036 | partial | could-not-run | yes |

## Check of every 'replicated' and 'proved/disproved' claim

False 'replicated' claims found: none. Lean proved or disproved claims: {"v1_b1": 0, "v2_b1": 0, "v2_b2": 0, "v2_pooled": 0}.
- 23195869 (code_heldout_code-v2): supported by the frozen code check = True. Verdict reproduced (reproduced (4 numbers vary run to run)); 12193 numbers compared, 4 raw mismatches, all 4 flagged run-to-run unstable and excluded by the frozen rule; 25262 shipped numbers were not regenerated. Compared files: auxiliary/nber_literature/reference_outputs/claim_rosters.csv, auxiliary/nber_literature/reference_outputs/evidence_report.md, auxiliary/nber_literature/reference_outputs/headline_counts.csv, auxiliary/nber_literature/reference_outputs/input_checksums.csv, auxiliary/nber_literature/reference_outputs/practical_threshold_counts.csv. Entry: `/work/repro/pyenv/bin/python auxiliary/nber_literature/src/build_evidence_package.py`. Public data: False. Contaminated: True.
- Caveat on 23195869: the regenerated numbers come from an auxiliary literature-count script, not from the paper's main empirical tables (the shipped main-table files were not regenerated). The call is true as stated (all regenerated numbers match the shipped outputs) but it is not a replication of the paper's main results. It is also contaminated and outside the public-data subset, so the headline is unaffected.

## Disclosures

- **Harness timeouts:** none. The external per-record limit (`ecc/ops/formal_record_limit.py`) killed no record in either code run. 22108378 completed normally under both v1 and v2 (partial). The original v2 batch-2 process was killed at about 15:27 GMT on 22 Nov (cause not logged); the wrapper then ran its 5 remaining records fresh, through the frozen entry point.
- **20442708, ENOSPC (pending):** code v2 b1 could-not-run includes ENOSPC (Errno 28) during pip install; infrastructure failure, rerun under frozen v2 pending (needs >= 5 GB free; not started). Excluded from the public-data headline by the eligibility rule.
- **Other could-not-run records with resource errors in their logs** (counted as could-not-run under the frozen rule; possibly infrastructure; not rerun):
  - v2_b1 20442708 (excluded data): Errno 28, No space left
  - v1_b2 24113303 (public data): Errno 28, No space left
  - v1_b2 21522732 (public data): Cannot allocate memory
  - v2_b2 14792036 (public data): Resource temporarily unavailable
  - v2_b2 24113303 (public data): Errno 28, No space left
  - v2_b2 21522732 (public data): Cannot allocate memory
  - Notes: 24113303: pip ran out of disk while installing torchvision (a required package, time_iteration, is also not on PyPI). 21522732: torch failed to allocate about 538 MB. 14792036 (v2): one of four R Markdown files crashed when a thread could not be created; it was partial under v1 (0 numbers compared), so this v1-to-v2 change is likely infrastructure, not method.
- **Exclusions:** 17 of 46 packages are outside the public-data subset under the README keyword rule (`v2/eligibility.py`, `ELIGIBILITY_22nov.json`; fixed at 14:13 GMT on 22 Nov, before tabulating by eligibility). Crude rule, not checked by a human.
- **Contamination:** the v2 overflow fix was prompted by a batch-1 v1 crash on 23195869. Rows 'without 23195869' drop it. Batch 2 is uncontaminated.
- **Code v2 entry points chosen by the local model from the README:** 22819480, 18763475, 18939177, 14171433.
- **Lean:** v2 runs the faithfulness gate before the prover, so its counts of proofs rejected as unfaithful are lower bounds. The two faithful v2 statements were not proved or disproved.
- **Not done:** judge calibration on dev with planted mutants; dev rerun under the exact frozen v2 settings.
