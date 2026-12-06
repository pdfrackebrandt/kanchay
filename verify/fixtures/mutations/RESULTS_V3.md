# Official v3 held-out mutation catalog (144 cases)

Recorded 13 Nov 2026, 17:50 Europe/London (GMT), on the frozen catalog
SHA-256 `a83cb87d947ea1015f1e5ca313be1f1393403fdcee8dccca189de1b06f67b688`
(`CATALOG_V3.sha256`, first pushed in `5bb49fd` *before* any v3 score).
New seeds (ols 1101–1112, fe 1201–1212, fd 1401–1412) and new templates,
with no case-id or seed overlap with v2. Headline rates use 95% Wilson
intervals. 0 runner errors.

## Official rates

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 24/24 | 1.000 | [0.862, 1.000] |
| Type B required recall | 24/24 | 1.000 | [0.862, 1.000] |
| Type B may-miss recall | 0/0 | — | — |
| Type C false-alarm rate | 36/96 | 0.375 | [0.285, 0.475] |
| Overall mutant recall (A + required B) | 48/48 | 1.000 | [0.926, 1.000] |
| Pre-declared limitations flagged as detections | 0/0 | — | — |

## Type A and Type B (correlation reported as a coefficient)

All 24 Type A and all 24 Type B required cases are hits. The two
templates are `ols_corr_as_coef` (existing) and `ols_corr_as_coef_manual`
(Pearson correlation via centred products, no `corrcoef` call). On every
Type B case, `known_truth` is not-recovered after inferring `y ~ x` from
the Intercept-plus-one-term output table.

## Type C false alarms (held-out y-transform controls)

All 36 false alarms are the *new* invariant y-transform clean controls,
12 seeds each:

- `ols_demean_both` (12): `known_truth` recovered; `y_shift` flagged.
- `ols_rank_yx` (12): `known_truth` not-applicable (rank transform is
  skipped, as designed); `y_shift` flagged.
- `fe_within_correct` (12): `known_truth` recovered; `y_shift` flagged.

A uniform location shift of `y` is cancelled by demeaning, by ranking,
and by a within (entity-demeaned) transform, so every printed number
stays put. `y_shift` still requires that, for a linear model that prints
an intercept, at least one number move by 1. Nothing moves, so the check
treats the intercept as frozen. That is the same “must move by 1” rule
that catches a hardcoded intercept on a mean-zero regressor. These
held-out controls show that the rule false-alarms on otherwise clean
location-invariant transforms that still print an intercept.

## Type C cases that stayed clean (60/96)

`ols_correct`, `fe_correct`, `fd_correct`, `fd_comment`, and
`fd_growth_correct` (12 seeds each). First differences and growth rates
skip `y_shift`, as intended, and do not false-alarm on this catalog.
Ordinary OLS and FE clean scripts remain at tier `reproduced+invariant`.
