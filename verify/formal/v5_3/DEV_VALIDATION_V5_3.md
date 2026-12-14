# Kanchay v5.3 dev validation (13 Dec 2026, dev packages only; held-out 40 and b6c not used)

| check | result |
|---|---|
| R1 unit test (pip-installed typing.py quarantined; package file code.py kept; numpy-free import of typing+tabulate ok) | PASS |
| R2 unit test (pkg/secureIT-project/extendingAPR-v1.0.1.zip -> package_src returns it; nested zip in a dir package unpacked, main.py found) | PASS |
| Synthetic tabulate fixture (portal/tests/make_fixture.py) through the v5.3 runner | replicated 24/24, no typing crash; R1 quarantined /work/ecc-jobs/rivendell_pkgcache/py/typing.py (typing-3.7.4.3) |
| 21419250 regression (v5.3 runner, --targets v5_3/TARGETS_DEV_V5_3.json) | replicated 492/492; regen_tokens.json saved; paper tables 126/126 (coverage 1.00, chance 0.115, p 4.9e-119, paper-full) |
| 15044955 regression | partial 0.9924 (1054 numbers, 8 mismatches) >= 0.9896 before; tokens saved (by the v5.3 safety net, id not in targets) |
| Repair arm 19614763 / 19568729 / 19866751 | see "Repair" below |

Note: before R1 the unchanged pipeline also failed 15044955 (typing crash from the shared cache), so the typing backport in the
shared cache (installed 12:35 London time) likely affected Python packages in the b6c run too.
The synthetic fixture now passes in the deterministic arm (tabulate is present in the shared cache), so it no longer exercises
the repair path; its value here is the typing check.

## Repair (driver_v5_3.py, deterministic arm = /work/repro/v5dev/det; started ~14:52 London time)
| dev package | status at ~15:20 London time | detail |
|---|---|---|
| 19614763 | could-not-run (final; 4 rounds: Qwen 3.8 27B x2, Claude Sonnet x2; stopped "no new valid action") | INLA, sf, sp, deposit's own infdisauction (install_local_r) and a run_plan all applied; blocker stays "object 'mapping' not found" in table-figure.Rmd (object never created by any shipped file; Sonnet said it could not locate it). Claude 0.14 USD. |
| 19568729 | running round 2 | Rcpp + mkdir data, neural-net + full run_plan (incl. the producer script) accepted |
| 19866751 | running round 1 | run_plan (99_run_all.R, absolute invoke) accepted; long simulations (50+ min in v5.1) |
Recovery so far: 0 of 1 finished. The >= 2 of 3 criterion is NOT yet met; v5.3 is NOT frozen and must not run on held-out until
the two pending packages finish and the held-out EG conditions (7, 8, 10, 11, freeze) are implemented.
Claude spend for v5.3 (EG + API checks + dev repair): 0.69 USD (ledger project kanchay-v5_3).
