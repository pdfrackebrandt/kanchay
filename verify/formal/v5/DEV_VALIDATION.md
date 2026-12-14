# Kanchay v5 dev validation (13 Dec 2026, development packages only; no held-out package used)

## Regression
- Network Goods 21419250 under v5/code_eval_v5.py (no overlay = deterministic v4i5b arm): replicated, 492/492 shipped numbers match.

## Component A (paper-table scorer, v5/paper_table_v5.py; thresholds fixed in PLAN_V5.md before these numbers)
- 21419250: 126 table targets (12 table blocks, pdftotext -layout); regenerated tokens from the dev v4i4 run match 126/126
  (coverage 1.00, chance 0.144, p 9e-107) -> paper-full. Agrees with the shipped-output result.
- 20801242 (157 targets, fallback rule), 19866751 (1), 19568729 (4): none (runs failed; no evidence), as expected.
- Negative sweep, 16 ordered cross-package pairs (4 regenerated token sets x 5 target sets): 0 paper-full, 0 paper-partial.
  Caveat found: a package with a huge regenerated token set (19866751) reaches 86-100% raw coverage of OTHER papers' targets,
  but its chance rate is equally high (0.88-1.0), so the margin and p rules reject it. The margin rule is essential.
- Limits: only 1 dev package has both a run that works and an open-access paper. Component A is validated as safe (no false
  positives) but its recall on packages without shipped outputs is untested on dev.
Details: v5/DEV_A_VALIDATION.json.

## Component B (repair agent, v5/repair_v5.py + v5/code_eval_v5.py), smoke test only
Planner (Qwen 3.8 27B, temperature 0) on three dev could-not-run packages, error tails from the v4i5 dev run:
- 19614763: correct diagnosis, INLA not installed -> install_r INLA from the INLA repo (valid action).
- 19568729: correct diagnosis (sf cannot load libproj) but proposed apt names "gdal"/"geos" that do not exist. Validator now
  checks apt-cache (EG round 2 condition); with feedback, round 2 proposed gdal-bin (accepted).
- 13732512: correct diagnosis (hard-coded Windows data paths) and correctly returned no action (no source edits allowed).
Deterministic vs repair arm on 19568729:
- Deterministic v4i5b arm (fresh run today): the sf/libproj failure is already fixed by v4i5b (Z6b); the package still fails
  because scripts run in the wrong order (2_clean_data.R runs before 1_filter_national_data.py produces its input) and
  Rcpp is not attached in one script. So the first real blocker is run order, which the run_plan action targets, but
  run_plan is NOT yet applied by the runner.
- Repair arm (overlay: apt gdal-bin, installed rc 0, logged): still could-not-run (run order is the blocker).
- Correction (13 Dec ~04:35): the "Python environment divergence" reported earlier was a misread of the first (default) pass
  while the run was still going. Both arms' final passes use the deposit-date venv (x2 applied in both). No bug.
Status: B is not ready to freeze. Needed: apply run_plan and prelude_assign via a per-run R profile, finish the 7-package dev
smoke, confirm no regression on 21419250 and 15044955 with the repair arm on.

## Round 2 smoke (13 Dec 2026 ~04:30-05:00 London time): run_plan and prelude_assign wired, multi-round driver (v5/driver_v5.py)
run_plan replaces the planned commands (built with the same entry._cmd_for); prelude_assign writes to a per-run copy of the shim
directory (the shared R profile is never modified); planner sees all commands in run order and up to 5 failing tails (3 KB total).
Deterministic arm = fresh v4i5b run today for every package; repair arm started after each package's deterministic run.

| dev package | deterministic (v4i5b) | repair arm | actions (Qwen 3.8 27B) | why not recovered |
|---|---|---|---|---|
| 13732512 | could-not-run | could-not-run | install 6 CRAN pkgs (already present) | hard-coded Windows data paths; needs a source edit or path mapping (not allowed) |
| 16895137 | could-not-run | could-not-run | install here | input CSVs not shipped (TFPData_updated.csv, monthlyCRSP.csv) |
| 19568729 | could-not-run | could-not-run | install data.table; run_plan (2_clean_data.R, 3_cnn.py) | run_plan applied as designed but the model left out 1_filter_national_data.py, which creates the input |
| 19614763 | could-not-run | could-not-run | install INLA from r-universe (failed, logged rc 1) | INLA is only on its own repo ("inla" option, chosen in the first smoke but not this time); no feedback on failed installs |
| 19866751 | could-not-run | could-not-run | none valid: run_plan with absolute paths into the work dir (rejected by validator); round 2 reply had no JSON | correct diagnosis (scripts find their dir from --file; need an absolute script path), but the whitelist cannot express it |
| 20801242 | could-not-run | could-not-run | install pbivnorm, Rsolnp (installed) | data files not shipped (airlinedata.dat, AppResults) |
| 14968870 | (deterministic run still going at write time) | pending | - | Rmosek (commercial solver) in the error tails |
| 21419250 | replicated 492/492 | same (no failed run, repair skipped) | - | no regression |
| 15044955 | partial (0.9896 match) | same (no valid action; deterministic result kept) | - | no regression |

**Dev recovery: 0 of 6 finished could-not-run packages (7th pending, very likely 0).** No regressions.
Wired actions behaved as designed: installers logged with rc, apt names checked, run_plan applied (commands replaced and logged),
the validator rejected out-of-package paths, and the shared shim directory stayed unchanged.
Per the owner-agent instruction (0/7 -> stop), v5 is NOT frozen and b6b is NOT launched.

### What would change the result (needs a new EG round before any change)
1. run_plan option to call a script by its absolute staged path (19866751; a generic fix like Z4).
2. Feed failed installs (rc != 0) back to the planner as rejected, so the next round tries another repo (19614763).
3. run_plan must list every script the default plan ran, or only reorder them (19568729 dropped the producer script).
4. Planner retry when a reply has no JSON (19866751 round 2).
Data-not-shipped (16895137, 20801242) and commercial solvers (14968870) are out of scope for any repair.

## b6b blind paper fetch (Component A)
v4i2/paper_fetch.py on the 25 b6b records (titles cleaned with code_eval.paper_title, same rule as earlier manifests; raw
Zenodo title kept as zenodo_title): 1 of 25 open-access PDFs found (23376509, 195 table targets, v5/TARGETS_B6B.json).
b6b deposits are 2025-2026 and mostly not yet open access or indexed, so Component A adds almost nothing on b6b.

## v5.1 dev rerun (13 Dec 2026 ~05:15-05:50 London time; fixes F1-F4 + F1b, EG GO with conditions)
Deterministic arm reused from the v5 smoke (fresh v4i5b runs, same day). Launch gate fixed before the rerun: >= 2 of 3 recover.

| dev package | v5 repair arm (before) | v5.1 repair arm (after) | what happened |
|---|---|---|---|
| 19866751 | could-not-run (no valid action) | still running at write time (run_plan 99_run_all.R, invoke absolute, cwd replication_package/scripts) | F1b worked: the plan was accepted and the pipeline now runs (19+ min of simulations, versus a 32 s path failure before). Outcome pending. |
| 19614763 | could-not-run | could-not-run (3 rounds) | F2 worked: INLA failed from r-universe, the model switched to the inla repo and INLA installed (rc 0). Next blocker: the authors' own package infdisauction (not on CRAN; not installable with the whitelist). Defect found: a failed install dropped from the overlay could be proposed again in a later round (it was). |
| 19568729 | could-not-run | could-not-run (2 rounds) | The model proposed only install data.table, never a complete run_plan; the input produced by 1_filter_national_data.py is still missing when 2_clean_data.R runs. |
| 21419250 | 492/492 | 492/492 (fresh run with the v5.1 runner, no overlay) | no regression |

**Recovered: 0 of 3 finished (19866751 pending; best case 1 of 3). Gate (>= 2 of 3) NOT met -> v5.1 not frozen, b6c not launched.**
Note: 19614763 and 19568729 ran on the v5.1 code before F1b (F1b only changes how paths are shown and normalized).

## v5.2 dev rerun (13 Dec 2026 ~05:50-06:20 London time; G1-G3, EG GO with conditions; gate >= 1 of 3 registered before the rerun)
Two plumbing bugs in the new G1 validator were found and fixed during the rerun (general, not package-specific; disclosed):
"./dir" paths were not normalized, and existence was checked against the 400-entry file list shown to the model (filled with
__MACOSX archive junk) instead of the package on disk; __MACOSX entries are now left out of the list shown to the model.

| dev package | v5.1 repair arm | v5.2 repair arm | what happened |
|---|---|---|---|
| 19614763 | could-not-run | could-not-run (3 rounds, final) | G1 worked: install_local_r installed the deposit's own package infdisauction (rc 0, logged); G2 kept INLA in place. Next blocker: "object 'mapping' not found" inside the Rmd. |
| 19568729 | could-not-run | could-not-run | G3 hint fired; the model proposed a full run_plan but dropped 0_install_r_packages.R (rejected by F3 as designed, twice) and kept the same order. |
| 19866751 | running (v5.1, 50+ min of real simulations) | same run (counts per EG condition 1) | pending |
| 21419250 | 492/492 | 492/492 (fresh, v5.2 runner) | no regression |
| 15044955 | partial 0.9896 | partial 0.9896 (no valid action; deterministic result kept) | no regression |

Gate status (~06:00): 0 of 2 finished recovered; only 19866751 is pending (its pipeline has run 54+ min). A watcher (v5/gate_watch_b6c.sh)
applies the registered gate mechanically when they finish: freeze + commit + launch b6c only if >= 1 recovers cleanly.
