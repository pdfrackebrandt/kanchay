Known-outcome packages for the code check (item 11 part A).

Each package has simulated data (seed 0, true coefficient of x equal to 0.5) under
`data/`, and ships `results/table.txt` as produced by running its own script
(`python3 verify/fixtures/known_truth/_build.py` regenerates data and tables).

Official bench set (Python, always runnable under `VERIFY_PYTHON`):
- `ols_correct_py` — correct OLS of y on x
- `fe_correct_py` — correct fixed effects (within id)
- `hardcoded_py` — writes a fixed results table
- `lag_unsorted_py` — lag taken in file order on an unsorted panel
- `threshold_py` — OLS after the absolute filter `x >= 2`
- `ignore_data_py` — reads the data and ignores it

The same six designs exist as `*_r` R copies. `rds_only_py` has only an `.rds`
input, for a later not-applicable case.

`python3 verify/bench_planted.py` prints how many of the four faulty packages get
a clean top tier and how many of the two correct ones are flagged. The line
recorded before item 10 is in `BENCH_BEFORE.txt`.
