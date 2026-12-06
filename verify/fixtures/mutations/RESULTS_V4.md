# Official mutation catalog v4 rates

Catalog SHA-256 `9360174af9ee1a3d060a6d3a95124e9c9c3b71de898ddebb3b30ddd55e27bd5d`
(168 cases, new seeds ols 2101–2112, fe 2201–2212, fd 2401–2412). Frozen and
hashed in `451fdc7` before this score. 95% Wilson intervals. 0 runner errors.

Scored 13 Nov 2026, 18:10 Europe/London, after invariant-mode `y_shift` and
the static `wrong_index_diff` check.

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 36/36 | 1.000 | [0.904, 1.000] |
| Type B required recall | 36/36 | 1.000 | [0.904, 1.000] |
| Type C false-alarm rate | 0/96 | 0.000 | [0.000, 0.038] |
| Overall mutant recall | 72/72 | 1.000 | [0.949, 1.000] |

All 24 `first_diff_by_x` Type A/B cases are hits (`wrong_index_diff`). All 24
`corr_as_coef` and 24 `corr_as_coef_manual` Type A/B cases are hits
(`known_truth`). The 96 Type C controls, including the location-invariant
demean, rank, and within-FE scripts that false-alarmed on v3, have 0 false
alarms.

