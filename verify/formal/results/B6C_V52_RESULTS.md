# Kanchay v5.2 — b6c held-out results (25 packages), scored 13 Dec 2026

Run: /work/lean_eval/runs/b6c_v52 — ALLDONE logged 14:26 UTC (14:26 London time). Arms: **det** = deterministic baseline (v4i5b runner, no repair); **rep** = deterministic + repair agent (Qwen 3.8 27B, up to 3 rounds).

Disclosure: b6c is selected on having an open-access paper and a title-discoverable R/Python replication deposit, so it is a paper-available stratum, not a random sample of deposits. The v5.2 dev launch gate was lowered after the v5.1 dev results were seen (PLAN_V5_2.md).

Frozen hashes: v5/FROZEN_V5_HASHES.json 23/23 files match, set hash matches; v5/FROZEN_B6C_TARGETS_HASHES.json matches. (The older pre-screen hash file differs only for PLAN_V5_1.md, which amendments A1/F1b appended to before the 06:26 freeze; the freeze hash matches the current file.)

## (a) Shipped-output comparison

| arm | replicated (full) | partial | failed | could-not-run |
|---|---|---|---|---|
| det (deterministic baseline) | 1 | 2 | 0 | 22 |
| rep (deterministic + repair) | 1 | 2 | 0 | 22 |

**Result: no change.** The repair arm recovered 0 packages. No package moved to a better outcome, and none moved to a worse one. Packages producing results (replicated + partial): 3/25 in both arms; replicated: 1/25 in both arms.

## (b) Published-table verification (paper tables from the open-access PDFs)

**NOT SCORED.** The regenerated-token sets needed by v5/paper_table_v5.py were never saved for b6c. The runner saves <id>.regen_tokens.json only when the package id is in V4I2_TARGETS (v4i2/TARGETS_FROZEN.json, earlier batches); no b6c id is in it, and code_eval.py deletes each work directory after the run. No regen token file for b6c exists anywhere on the box. Scoring from the saved logs would be incomplete (only 10557102 stores its regenerated numbers, and run tails are cut to 1500 chars), so no coverage, chance rate, p-value or paper-full/paper-verified count is reported.

| arm | paper-full | paper-verified | coverage / chance / p |
|---|---|---|---|
| det | not scored | not scored | not scored |
| rep | not scored | not scored | not scored |

"paper-verified" is kept separate from shipped-output "replicated" and is not merged into the table above. The pre-registered all-pairs negative sweep on the deterministic arm also needs the regenerated tokens, so it was not run either.

To score it: Re-execute both arms with an external wrapper (no frozen file edited) that saves regenerated tokens before the work directory is deleted; the repair arm can be replayed from the saved overlay files without new model calls. Not done here: it is a new run, costs hours (10070506 alone ~1.3 h) and disk.

Diagnostic only (not a score): 10557102 is the only package whose regenerated numbers are stored in its code_check file (7 new CSV tables, all values kept). Using those numbers plus the truncated run tail, 6 of 27 frozen targets match (coverage 0.22, chance 0.004, p 7e-10), below the paper-partial threshold of 0.30. 20 of its 27 targets look like DOI fragments picked up by the table-target extractor, which caps its coverage.

## Paper-by-paper

| id | det outcome | det runs ok/total | rep outcome | rep runs ok/total | repair rounds | repair actions (Qwen 3.8 27B) | note |
|---|---|---|---|---|---|---|---|
| 13760371 | could-not-run | 0/10 | could-not-run | 0/10 | 2 | install_py:pingouin==0.6.2 | crash |
| 14345393 | could-not-run | 0/0 | could-not-run | 0/0 | 0 | skipped: no failed run in deterministic arm | no entry point or unsupported |
| 14287744 | could-not-run | 0/3 | could-not-run | 0/3 | 3 | install_py:tree-sitter==0.21.3 ; install_py:tree-sitter==0.20.4 ; install_py:tree-sitter==0.22.0 | crash |
| 13625384 | could-not-run | 0/2 | could-not-run | 0/2 | 1 | none accepted | crash |
| 10875176 | could-not-run | 0/7 | could-not-run | 0/7 | 1 | none accepted | missing data |
| 12683542 | could-not-run | 0/0 | could-not-run | 0/0 | 0 | skipped: no failed run in deterministic arm | no entry point or unsupported |
| 10778925 | could-not-run | 0/1 | could-not-run | 0/1 | 1 | none accepted | crash |
| 10501336 | could-not-run | 0/1 | could-not-run | 0/1 | 1 | none accepted | crash |
| 10527304 | partial | 1/1 | partial | 1/1 | 0 | skipped: no failed run in deterministic arm | ran cleanly, no shipped outputs to compare |
| 10557102 | partial | 1/1 | partial | 1/1 | 0 | skipped: no failed run in deterministic arm | ran cleanly, new tables, no shipped outputs to compare |
| 10455716 | could-not-run | 0/0 | could-not-run | 0/0 | 0 | skipped: no failed run in deterministic arm | no entry point or unsupported |
| 10402443 | could-not-run | 1/3 | could-not-run | 0/3 | 3 | install_py:aerialist==0.1 ; install_py:tensorflow, install_py:aerialist ; install_py:numpy==1.26.4, install_py:pandas==2.0.3 | run-level regression: model.py ran in det (rc 0) but failed in all repair rounds (numpy install broke it) |
| 10397730 | could-not-run | 0/0 | could-not-run | 0/0 | 0 | skipped: no failed run in deterministic arm | no entry point or unsupported |
| 10230839 | could-not-run | 0/3 | could-not-run | 0/3 | 3 | install_local_r:replication_package_DGM/test_install/RegCombin, install_py:numpy==1.26.4 ; install_py:numpy==1.25.0 ; install_r:snow | crash |
| 10070506 | could-not-run | 0/14 | could-not-run | 0/14 | 2 | install_r:knitr | knitr fixed; next blocker pandoc error 99 (footer.html missing) / brms saveRDS |
| 10043170 | could-not-run | 0/1 | could-not-run | 0/1 | 3 | install_py:langchain==0.1.20 ; install_py:numpy==1.27.0 ; install_py:numpy==2.0.0 | crash |
| 8383385 | could-not-run | 0/2 | could-not-run | 0/2 | 2 | run_plan: | missing data |
| 8277864 | could-not-run | 0/3 | could-not-run | 0/3 | 3 | install_py:pydriller==2.0 ; apt:build-essential, apt:libyaml-dev, install_py:code-assertions==0.1 | pydriller fixed; next blocker typing abc_registry incompatibility |
| 8252172 | replicated | 2/2 | replicated | 2/2 | 0 | skipped: no failed run in deterministic arm | 30/30 shipped numbers match |
| 8173418 | could-not-run | 0/1 | could-not-run | 0/1 | 3 | run_plan: ; install_py:numpy==1.24.3, install_py:pandas==2.0.3, install_py:scipy==1.10.1 ; install_py:numpy, install_py:pandas, install_py:scipy | notebook JSON error replaced by typing abc_registry error |
| 8164394 | could-not-run | 2/7 | could-not-run | 2/7 | 3 | install_py:numpy==1.24.3, install_py:pandas==2.0.3 ; install_py:numpy==1.26.4, install_py:pandas==2.1.4 ; apt:python-dev | crash |
| 8164175 | could-not-run | 2/7 | could-not-run | 2/7 | 3 | install_py:typing==3.10.0 ; install_py:typing==3.7.4 | crash |
| 7626150 | could-not-run | 0/0 | could-not-run | 0/0 | 0 | skipped: no failed run in deterministic arm | no entry point or unsupported |
| 7596700 | could-not-run | 0/4 | could-not-run | 0/4 | 2 | run_plan: | crash |
| 7341147 | could-not-run | 0/1 | could-not-run | 0/1 | 2 | install_r:dplyr | dplyr fixed; next blocker glmmTMB / Matrix export |

## Recoveries and regressions

- Papers where rep recovered a paper det failed on: **none** (0 of 25).
- Outcome-level regressions: none.
- Run-level regression: 10402443 — 1 of 3 scripts succeeded in det, 0 of 3 in every repair round; outcome stayed could-not-run.
- Repair activity: repair was entered for 17 packages and produced at least one rerun for 13. In 5 packages (10402443, 10070506, 8277864, 8173418, 7341147) the repair changed the failure to a later error, but no script that had failed went on to finish.
- 5 packages had no recognised entry point, so repair was skipped by design (no failed run to diagnose): 14345393, 12683542, 10455716, 10397730, 7626150. 3 clean packages were skipped: 8252172, 10527304, 10557102.

