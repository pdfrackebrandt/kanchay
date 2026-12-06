# Seeded-error bench, first run

Recorded from a real run of `verify/bench_mutate.py` on 13 Nov 2026,
Europe/London (GMT), with `VERIFY_PYTHON=/work/repro/pyenv/bin/python`.
The machine-readable record is `RESULTS.json`. The scoring rules and the
pre-declared pass bars are in `docs/VALIDATION_PLAN.md`. A first attempt
that used a seed-0 distractor column (identical to `x`), a broken
`fe_pooled` script, and a threshold filter that left too few rows, was
discarded; this file is only the post-fix run.

## Headline

| Metric | Result | Pre-declared bar |
|---|---|---|
| Type A recall (result-changing edit, original table kept) | 7 / 7 = 1.00 | 1.00 |
| Type C false-alarm rate (declared clean set) | 0 / 7 = 0.00 | 0.00 |
| Type B held-out recall, required cases | 6 / 7 ≈ 0.86 | ≥ 0.80 |
| Type B held-out recall, pre-declared `may_miss` cases | 2 / 7 ≈ 0.29 | not barred; document misses |
| Type B held-out recall, all should-detect | 8 / 14 ≈ 0.57 | — |
| Type B in-sample (the original four planted faults) | 4 / 4 = 1.00 | reference only, not held-out |
| Inter-run disagreements (correct OLS and FE, twice) | 0 | 0 |

The three numeric bars on this tiny catalog are met. That is necessary, not
sufficient, for saying the verifier works, and it is not a go for going
public: there is still no external real-package measurement, and the maths
bench has not been rerun.

## What slipped through

- **`B_ols_hardcode_intercept` (required Type B miss).** The script computes
  a correct OLS and then writes the intercept as 0, keeping the slope. The
  package reproduces its own table, keeps `reproduced+invariant`, and the
  planted shift still recovers (the slope moves by δ). Unit rescale does not
  catch it either, because `x` is mean-zero, so the intercept is invariant
  to rescaling `x`. A wrong intercept on a centred regressor is a real hole.
- **Pre-declared `may_miss` cases that were missed (5 of 7):**
  - `B_ols_filter_on_y` — sample selected on `y`; planted shift is
    not-applicable; invariants pass.
  - `B_fe_wrong_group` — demean by time `t` instead of `id`; still linear in
    `y`, so the planted shift recovers and invariants pass.
  - `B_fe_pooled` — pooled OLS instead of fixed effects; same reason.
  - `B_lag_future` and `B_lag_shift2` — wrong lag after a correct sort;
    planted shift is not-applicable; invariants pass because row order is
    already sorted away.
- **Pre-declared `may_miss` cases that were caught (2 of 7):**
  `B_ols_sort_y_head` and `B_fe_demean_y_only` (both `known_truth =
  not-recovered`).
- **Documented limitation, as expected:** `C_ols_threshold_x` (a legitimate
  `x >= 2` filter) is flagged by `unit_rescale` and is not counted as a
  false alarm. `C_ols_age18` (filter on a non-regressor `age`) and
  `C_ols_subset_treated` stayed clean.

Required Type B hits were: file-order row drops (`row_shuffle`), a sign
flip on the reported slope (`known_truth` not recovered), a regression on
the wrong column, rounding `y` before estimation, and using `x²` in place
of `x`.
