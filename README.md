<div align="center">

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.png">
  <img src="docs/logo-light.png" alt="Kanchay" width="453">
</picture></p>

**Rerun a paper's code, check its maths, report honestly.**

[![Kanchay's page](https://img.shields.io/badge/page-rackebrandt.pe%2Fkanchay-5B3E8E)](https://rackebrandt.pe/kanchay/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/pdfrackebrandt/kanchay)](https://github.com/pdfrackebrandt/kanchay/commits/main)
[![GitHub stars](https://img.shields.io/github/stars/pdfrackebrandt/kanchay?style=social)](https://github.com/pdfrackebrandt/kanchay/stargazers)

[Kanchay's page](https://rackebrandt.pe/kanchay/) ·
[Quickstart](#quickstart-one-command-under-a-minute) ·
[Results](#honest-status) ·
[Integration guide](INTEGRATION.md) ·
[Report a bug](https://github.com/pdfrackebrandt/kanchay/issues/new)

| *Measuring Markets for Network Goods* (development) | Held-out code, 40 packages | Lean, 195 held-out claims |
|:-:|:-:|:-:|
| **492 / 492** numbers reproduced | **11 / 13** held-out papers that ran partly reproduced (none fully yet) | **0 / 195** proved |

</div>

Kanchay takes a research paper (PDF) and, optionally, its replication package. It returns a mechanical report:

- **Code.** It installs the CRAN/PyPI packages the scripts name (on the host, with network), then reruns the package (R or Python) in a sandbox with no network, then compares every regenerated number with the outputs the authors shipped (relative tolerance 1e-6). Then it stress-tests the result: shuffling rows, rescaling units, jittering the data, shifting y and planting a known effect. This catches outputs that don't depend on the data at all. Verdicts are `reproduced`, `partial`, `failed` and `not-runnable` (the API calls the last one `could-not-run`).
- **Maths.** It extracts theorems and propositions, checks symbolic claims with sympy, and attempts Lean 4 + Mathlib statements and proofs for a few core claims. A statement is only reported as proved if the Lean statement is also judged faithful to the paper.
- **AI opinion (optional, uncalibrated).** Free open models read a blinded copy and give scores. These are labelled opinion, not forecasts.

Licence: Apache-2.0 (see [`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Integration guide (HTTP API, Docker, badge spec): [`INTEGRATION.md`](INTEGRATION.md).

## Quickstart (one command, under a minute)

Needs Linux with `python3`, `bubblewrap`, `prlimit` (util-linux) and `poppler-utils`. The first run also needs network access to pip-install numpy and pandas into `.venv`.

```
bash quickstart.sh
```

This runs two synthetic packages with known answers. On a clean machine it prints:

```
ols_correct_py   verdict=reproduced  tier=reproduced+invariant  numbers=6 mismatches=0  metamorphic=passed  known_truth=recovered
hardcoded_py     verdict=reproduced  tier=reproduced  numbers=6 mismatches=0  metamorphic=failed  known_truth=not-recovered
```

The second package writes a hard-coded table, so it "reproduces" its own shipped output perfectly. The stress tests catch it: its outputs don't move when the data change. That is the point of the tool. A number matching is not the same as a result being checked.

For a real paper: `verify/run.sh paper.pdf path/to/package_dir_or_zip out_dir`. R packages need R (`verify/setup.sh` installs R from conda-forge and Lean 4 + Mathlib). `verify/run.sh` executes untrusted code. Run it only through the built-in bubblewrap sandbox or on a throwaway machine.

## Demo: *Measuring Markets for Network Goods* (development package, not held-out)

The replication package is public on Zenodo (10.5281/zenodo.21419250, R and Python). Rerunning it gives **reproduced: 492 regenerated numbers compared with the shipped outputs, 0 mismatches**. The original run took about 90 s; a rerun from this tree on 6 Dec 2026 matched it, with 54 s of package runtime. The saved report is `verify/demo/measuring_markets/report.md`. The data stress tests were skipped for this package (`metamorphic: skipped`), so under the badge spec in `INTEGRATION.md` it would not earn the top code badge. We used this paper during development, so it shows that the pipeline works, not how accurate it is. Its single proposition could not be formalised in Lean by the small local model, so this paper has no Lean result.

## Honest status

**Held-out code replication: of the 13 held-out papers that ran, 11 partly reproduced their published numbers (automatic check); none fully yet.** 27 more could not run, mostly because of setup problems (packages that would not install), not missing code; fixing the runtime is the next step.

These were fresh public-data replication packages from economics journals on Zenodo, frozen and hashed before scoring, and never used to tune the code. Labels are automatic. A full replication would also need a blind hand check against the paper, but no package qualified for one.

| Batch (frozen code version) | Finished / selected | Replicated | Partial | Failed | Could not run |
|---|---|---|---|---|---|
| b3 (v4infra3) | 20 / 21 | 0 | 3 | 1 | 16 |
| b4 (v4infra4) | 12 / 15 | 0 | 5 | 1 | 6 |
| b5 (v4infra4, journals with pre-publication reproducibility checks) | 8 / 9 | 0 | 3 | 0 | 5 |
| **Total** | **40 / 45** | **0** | **11** | **2** | **27** |

The runs were stopped on 24 Nov 2026 with 5 packages unfinished. "Partial" means some regenerated numbers matched the shipped outputs. A full replication means the whole package reran and its numbers matched the paper's own tables. No package met that bar. The closest case is described below: two tables reproduced exactly, but other scripts in the package failed.

Why so many could not run (diagnosis of b3 in `verify/formal/results/B3_CNR_DIAGNOSIS.md`):
- **Environment and installation:** most failures. Examples are R packages that exist only on GitHub, packages that need system libraries, archived CRAN versions, a missing Python–R bridge, and parallel workers dying inside the sandbox.
- **Author-side problems:** data not shipped, file paths that only work on the authors' machines, and missing tools such as Stata.
- **Compute:** script time limits (up to 2 h per script) and out-of-memory kills on a 15 GB machine. Killed packages were not counted as failures.

**What does work:**
- **The honest checker.** On the planted-fault fixtures (`verify/fixtures/known_truth`, `verify/fixtures/mutations`), packages that only reproduce their own outputs are not given a clean top tier.
- **Paper-table reproduction (partial package, from an earlier batch, b2).** For held-out package 14171433, paper Table 1 was regenerated exactly: 360/360 numbers equal to the shipped outputs, and 267 parsed paper cells match. All 30 cells of Table 2 match. Its official label stays `could-not-run`, because its figure scripts failed under the frozen rule (`verify/formal/results/V4I2_HANDCHECK.json`).

**Lean (maths), held-out, frozen v2:** 195 claims from 42 recent arXiv econ.TH papers. 0 proved (95% interval 0–2%), 0 disproved, and 193 could not be stated faithfully. 109 statements compiled, but 28 were vacuous and 79 were judged unfaithful to the paper. The remaining 2 were faithful statements, but neither could be proved. So the faithful-statement rate is 2/195 (95% interval 0–4%) (`verify/formal/results/HELDOUT_V2_FINAL_22nov.md`). Later prover versions (v5–v7) were tried on development papers only and have no held-out score. Turning economics prose into faithful Lean statements is the open problem here.

## What is not in this repository

- **Paper text.** The excerpts of arXiv papers used for the Lean evaluation (`verify/formal/sets/lean_*.json`) are replaced by a sha256 stub plus the arXiv id. Rerunning the Lean evaluation means fetching the papers again. The frozen hashes in `verify/formal/FROZEN_*` refer to the original, unredacted files.
- **The research programme** that used this checker: blinded abstracts, screening models, private referee ledgers. Model transcripts and a separate external validation set are also left out.
- Paths in result files are rewritten from the build machine's layout to `/work/...`.

## Layout

- `verify/`: the checker (`run.sh`, `code_check.py`, `math_check.py`, sandbox, metamorphic and known-truth tests).
- `verify/formal/`: held-out evaluation code, frozen protocols, hashes and results. This is research harness code, kept as it was run. It expects a writable work root (`/work/...` by default; override with the environment variables at the top of each script, e.g. `VERIFY_INFRA_DIR`, `CODE_EVAL_WORK`, `VERIFY_LEAN_PROJECT`). The optional paid Lean translator (`model_fallback.py`) refuses all paid calls unless `KANCHAY_PAID_CAP_USD` is set.
- `api/`: minimal HTTP API (FastAPI).
- `platform/`, `web/`: local prototype of a review platform. Payments and identity are stubs.
- `third_party/`: reused code with licences.

Tests: `python3 -m unittest discover -s platform/tests` and the `web/tests` suite listed in `INTEGRATION.md`. Some internal identifiers (`rivendell_verify`, the `RIVENDELL_*` environment variables of the `web/` prototype, and the `ecc-research` contact in polite-pool User-Agent strings) still use earlier project names. They are kept for compatibility and will be renamed in a later release.
