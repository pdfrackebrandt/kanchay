# Original 33-case catalog, after the new detectors

Recorded 13 Nov 2026, Europe/London (GMT), with the detectors in
`e42840b`. Compare with `RESULTS.md` (the pre-detector run).

| Metric | Before | After |
|---|---|---|
| Type A recall | 7/7 = 1.00 | 7/7 = 1.00 |
| Type C false-alarm rate | 0/7 = 0.00 | 0/7 = 0.00 |
| Type B required recall | 6/7 ≈ 0.86 | 9/9 = 1.00 |
| Type B `may_miss` recall | 2/7 ≈ 0.29 | 2/2 = 1.00 (only the two that remain `may_miss`) |
| In-sample four planted faults | 4/4 = 1.00 | 4/4 = 1.00 |
| Inter-run disagreements | 0 | 0 |

Newly caught, as intended: `B_ols_hardcode_intercept` (`y_shift`),
`B_ols_filter_on_y` (`outcome_filter`), `B_lag_future` (`lookahead`).
`C_ols_age18` and `C_ols_subset_treated` stay clean. `C_ols_threshold_x`
is still flagged by `unit_rescale` (documented limitation).

Still not detected, and now labelled limitations rather than silent
misses: `B_fe_wrong_group`, `B_fe_pooled`, `B_lag_shift2`.
