# Official v2 mutation catalog, rescored (796 cases)

Recorded 13 Nov 2026, 17:44 Europe/London (GMT), on the frozen catalog
SHA-256 `3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e`
(`CATALOG_V2.sha256`, first pushed in `061e6e8`). These rates use the
13 Nov 2026 detectors (`y_shift` skipped on differences and growth
rates; `known_truth` inferred from a simple Intercept-plus-one-term
output table). The catalog hash is unchanged. Headline rates use 95%
Wilson intervals. 0 runner errors.

The pre-fix official v2 rates in `RESULTS_V2.md` (13 Nov 2026, 17:01
Europe/London) are kept as the historical record and are not overwritten.

## Official rescored rates

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 194/194 | 1.000 | [0.981, 1.000] |
| Type B required recall | 247/261 | 0.946 | [0.912, 0.968] |
| Type B may-miss recall | 30/83 | 0.361 | [0.266, 0.469] |
| Type C false-alarm rate | 0/213 | 0.000 | [0.000, 0.018] |
| Overall mutant recall (A + required B + may-miss B) | 471/538 | 0.875 | [0.845, 0.901] |
| Pre-declared limitations flagged as detections | 0/45 | 0.000 | [0.000, 0.079] |

The headline Type B required rate and overall mutant recall are the same
as the pre-fix official run, but the *composition* of the 14 Type B
required misses changed, and the Type C false-alarm rate fell from
20/213 to 0/213.

## Type B required: what changed

All 14 pre-fix misses were `B_ols_corr_as_coef_s101`–`s114`
(`known_truth` not-applicable, “no formula found”). After the output-table
formula inference, all 14 are hits (`known_truth` not-recovered,
`product_detected` true).

All 14 new misses are `B_ols_first_diff_by_x_s101`–`s114`. These were
hits in the pre-fix run. The scripts first-difference `y` (and `x`) in
the wrong grouping or order, then run `smf.ols("y ~ x")`. Skipping
`y_shift` whenever the script differences `y` — the change that removed
the Type C first-difference false alarms — also skips the check on these
required Type B cases. `known_truth` is recovered (the unstandardized
slope still moves by `δ`), and the official verdict stays
`reproduced+invariant`. The Type A siblings remain hits via the
number-differ. This is an honest product miss introduced by the
location-shift skip, not a runner error.

Net Type B required recall is unchanged at 247/261.

## Type C false alarms

None. The 20 pre-fix false alarms (`C_fd_fd_correct` and
`C_fd_fd_comment`, seeds 401–410) now skip `y_shift` and stay at tier
`reproduced+invariant`. The other 193 Type C cases remain clean.

## Notable may-miss Type B (pre-declared, not counted as required)

Unchanged in outline: `id_as_regressor` 0/15, `na_zero` 0/15,
`fd_level` 0/10, `weights_abs_x` 1/14 (from the official summary
by-mutator table).
