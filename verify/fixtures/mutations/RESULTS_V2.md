# Official v2 mutation catalog (796 cases)

Recorded 13 Nov 2026, 17:01 Europe/London (GMT), on the frozen catalog
SHA-256 `3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e`
(`CATALOG_V2.sha256`, first pushed in `061e6e8`). Headline rates use 95%
Wilson intervals. 0 runner errors in the official run.

## Harness fix applied before this official run

Four script templates (`ols_corr_as_coef`, `ols_weights_abs_x`,
`ols_more_decimals`, `fe_id_as_regressor`) used a non-raw triple-quoted
string, so `f.write("term estimate se\n")` was written into `main.py` as
an unterminated string. The first pass therefore died with
`SyntaxError` on the Type B `corr_as_coef` / `weights_abs_x` /
`id_as_regressor` cases (28, then 43 including later `id_as_regressor`
seeds). Fourteen Type A `corr_as_coef` cases had also been counted as
hits solely because the script was not-runnable.

The templates were switched to raw strings. Catalog *metadata* (and
therefore the frozen catalog hash) did not change, because the hash is
over script names, not bodies. `G.load_frozen()` still accepts
`3b8cf724…`. A unit test (`test_all_script_templates_parse`) now
`ast.parse`s every `SCRIPTS` body. Error rows and the 14 invalid Type A
not-runnable hits were stripped, and the official run below is of the
fixed templates.

This was a harness / catalog-template bug, not a Rivendell miss.

## Official rates

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 194/194 | 1.000 | [0.981, 1.000] |
| Type B required recall | 247/261 | 0.946 | [0.912, 0.968] |
| Type B may-miss recall | 30/83 | 0.361 | [0.266, 0.469] |
| Type C false-alarm rate | 20/213 | 0.094 | [0.062, 0.141] |
| Overall mutant recall (A + required B + may-miss B) | 471/538 | 0.875 | [0.845, 0.901] |
| Pre-declared limitations flagged as detections | 0/45 | 0.000 | [0.000, 0.079] |

## Type B required misses (honest product misses)

All 14 misses are `B_ols_corr_as_coef_s101`–`s114`. The script reports
`corr(x, y)` as the coefficient while regenerating the shipped table, so
the package is internally consistent. `known_truth` is not-applicable;
`y_shift` passes; the official verdict is `reproduced` at tier
`reproduced+invariant`. The 14 Type A siblings (same mutator, shipped
table still has the OLS number) are all hits. So `corr_as_coef` is
14/28 overall: caught when the table is stale, missed when the table is
rewritten to match the wrong number.

## Type C false alarms (honest product false alarms)

All 20 false alarms are the first-difference *clean* controls:
`C_fd_fd_correct` and `C_fd_fd_comment`, seeds 401–410. The script
first-differences `y` and `x`, then runs `smf.ols("y ~ x")` on the
differences. The `y_shift` check adds 1 to the *levels* column `y` and
expects the intercept to move by 1. First-differencing cancels a
location shift, so the intercept does not move and the check flags a
violation (`metamorphic_violations: ['y_shift']`; tier drops from
`reproduced+invariant` to `reproduced`). The same file already skips
`y_shift` for lags and for log/sqrt of `y`, “where the relation does
not hold.” First differences belong to that family. This is a product
false alarm, not a dirty Type C script.

The other 193 Type C cases (OLS, FE, lag clean controls, comments,
benign `more_decimals`, legitimate `age` / `treated` filters) are
clean.

## Notable may-miss Type B (pre-declared, not counted as required)

- `id_as_regressor` 0/15, `na_zero` 0/15, `fd_level` 0/10 (levels
  instead of first differences — a specification choice),
  `weights_abs_x` 1/14.

## Group recall among scored mutants

| Group | Hits/n | Rate | 95% Wilson CI |
|---|---|---|---|
| cleaning | 80/80 | 1.000 | [0.954, 1.000] |
| filter | 42/42 | 1.000 | [0.916, 1.000] |
| row_subset | 42/42 | 1.000 | [0.916, 1.000] |
| transform | 42/42 | 1.000 | [0.916, 1.000] |
| units | 56/56 | 1.000 | [0.936, 1.000] |
| wrong_regressor | 28/28 | 1.000 | [0.879, 1.000] |
| lag | 80/95 | 0.842 | [0.756, 0.902] |
| reporting | 70/84 | 0.833 | [0.739, 0.898] |
| fe_bug | 30/45 | 0.667 | [0.521, 0.786] |
| weights | 1/14 | 0.071 | [0.013, 0.315] |
| specification | 0/10 | 0.000 | [0.000, 0.278] |
