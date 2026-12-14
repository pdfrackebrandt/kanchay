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
| **492 / 492** numbers reproduced | **17 / 40** packages now produce results (13 before); none confirmed fully yet | **0 / 195** proved |

</div>

Kanchay takes a research paper (PDF) and, optionally, its replication package. It returns a mechanical report:

- **Code.** It installs the CRAN/PyPI packages the scripts name (on the host, with network), then reruns the package (R or Python) in a sandbox with no network, then compares every regenerated number with the outputs the authors shipped (relative tolerance 1e-6). Then it stress-tests the result: shuffling rows, rescaling units, jittering the data, shifting y and planting a known effect. This catches outputs that don't depend on the data at all. Verdicts are `reproduced`, `partial`, `failed` and `not-runnable` (the API calls the last one `could-not-run`).
- **Maths.** It extracts theorems and propositions, checks symbolic claims with sympy, and attempts Lean 4 + Mathlib statements and proofs for a few core claims. A statement is only reported as proved if the Lean statement is also judged faithful to the paper.
- **AI opinion (optional, uncalibrated).** Free open models read a blinded copy and give scores. These are labelled opinion, not forecasts.

Licence: Apache-2.0 (see [`LICENSE`](LICENSE), [`NOTICE`](NOTICE)). Integration guide (HTTP API, Docker, badge spec): [`INTEGRATION.md`](INTEGRATION.md).

## Latest results (December 2026)

An agent runs a paper's code, and Kanchay checks whether the paper's claims hold.

- **CORE-Bench Hard public test:** with a strong agent runner (Claude Sonnet 5.5), Kanchay's checker got **29/45 = 64.4%** of tasks correct (95% CI 50-77%). Scored once, on frozen code. With the local model Qwen 3.8 27B it got 1/45. On the [HAL leaderboard](https://hal.cs.princeton.edu/corebench_hard), Claude Code with Opus 4.5 has 77.78% and with Sonnet 4.5 has 62.22%. These are not like-for-like setups, and the test answers are public.
- **Network Goods:** 492/492 shipped output numbers and 126/126 paper-table numbers reproduced (development paper).
- **Replication packages:** a strong runner in front of the checker on 25 Zenodo packages, all finished. Shipped outputs fully matched on 4 packages; paper-table numbers found well above chance on 4 packages. 11 runs were audit-flagged. Details in [RESULTS_DEC_2026.md](RESULTS_DEC_2026.md).
- **Model-agnostic runner:** one provider interface, Claude today, any OpenAI-compatible endpoint by environment variables. Grok has not been tested yet.

Details and caveats: [RESULTS_DEC_2026.md](RESULTS_DEC_2026.md). Project page: [rackebrandt.pe/kanchay](https://rackebrandt.pe/kanchay/).

## Map of this repository

| Path | What it is |
|---|---|
| [`verify/`](verify/) | The checker: code rerun, output comparison, maths checks, sandbox, stress tests. |
| [`verify/portal/`](verify/portal/) | Upload-to-badge portal (PDF + package in, badge and audit certificate out). |
| [`verify/formal/`](verify/formal/) | Evaluation code, frozen protocols and hashes. `v5/` is the CORE-Bench runner and checker; `v6/` is the strong-runner arm and the paper check. |
| [`verify/formal/results/`](verify/formal/results/README.md) | Results. Start with the [index](verify/formal/results/README.md). |
| [`RESULTS_DEC_2026.md`](RESULTS_DEC_2026.md) | December 2026 results: CORE-Bench Hard, Network Goods, replication packages, caveats. |
| [`verify/demo/measuring_markets/`](verify/demo/measuring_markets/) | Saved demo report for Network Goods. |
| [`api/`](api/), [`platform/`](platform/), [`web/`](web/) | HTTP API and the local review-platform prototype. |
| [`docs/`](docs/) | Specs, plans and reviews. [`AGENTS.md`](AGENTS.md) holds the working rules. |
| [`INTEGRATION.md`](INTEGRATION.md) | HTTP API, Docker and badge spec. |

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

**Held-out code replication, after the runtime fixes (rerun of 13 Dec 2026): 17 of the 40 held-out packages now produce results, up from 13. None is a confirmed full replication yet.** 23 still could not run.

What the 17 look like:
- **4 shipped outputs we could compare, and mostly match.** 8095574 matches 198 of 198 numbers (but 11 of its 13 scripts failed). 21486584 matches 98% of 7,181. 19670063 matches 96% of 877. 24358451 matches all 2,239, but only after ignoring 4 values that change on every run (such as timestamps), so it counts as partial until a blind hand check against the paper.
- **10 ran, but the package ships no output files**, so the checker had nothing to compare. These are "ran, not verified", not "partly reproduced". The earlier wording ("11 of 13 partly reproduced") was too generous: 7 of those 11 were this kind.
- **3 disagree with the shipped outputs** (about half the numbers match, or the outputs do not line up), or hit the time limit part-way.

This is a rerun of the same 40 held-out packages with a fixed runtime (code version v4infra5b). We chose the fix classes after seeing why these packages failed, so it is not an out-of-sample estimate. We never tuned on them: the fixes were validated on development packages, and the code and scorer were hashed before the rerun. The old results stay in this repo, and the two are not pooled. A full replication also needs a blind hand check against the paper, and no package has had one yet.

| Batch | Finished / selected | Replicated | Partial | Failed | Could not run |
|---|---|---|---|---|---|
| b3 | 20 / 21 | 0 → 0 | 3 → 3 | 1 → 2 | 16 → 15 |
| b4 | 12 / 15 | 0 → 0 | 5 → 7 | 1 → 1 | 6 → 4 |
| b5 (journals with pre-publication reproducibility checks) | 8 / 9 | 0 → 0 | 3 → 4 | 0 → 0 | 5 → 4 |
| **Total** | **40 / 45** | **0 → 0** | **11 → 14** | **2 → 3** | **27 → 23** |

Each cell is before → after (frozen v4infra3/v4infra4 results, then v4infra5b). Full table: `verify/formal/results/HELDOUT40_V4I5B.md`. The earlier runs were stopped on 24 Nov 2026 with 5 of the 45 selected packages unfinished. "Partial" means the package ran and some numbers matched, or it ran and nothing could be compared. A full replication means the whole package reran and its numbers matched the paper's own tables.

What changed (generic runtime fixes, listed in `verify/formal/results/HELDOUT40_CAUSES_10dec.md`): R packages installed as binaries from the snapshot dated at deposit time, GitHub-only and archived R packages found, system libraries installed, CPU-only PyTorch, author file paths remapped, and run-time values ignored when comparing. Scoring rules were set before the rerun: a flip that depends only on ignoring run-time values counts as partial, and a disk-guard skip never counts as a replication. The first rule applied once (24358451, above). The disk-guard rule never fired, and no PyTorch install ignored its date cap.

What still blocks the other 23 (`verify/formal/results/HELDOUT40_V4I5B_CAUSES.md`, read from run logs):
- **Runtime problems we can fix: 12.** Libraries too new for old code (sklearn, pandas, ggplot2), archived or GitHub-only packages not resolved, a missing Java library, a missing Python module in the per-package environment, and one unhandled script-path pattern.
- **Needs more time, memory or cores: 8.** Scripts that hit the 2 h limit or the 12 GB memory limit.
- **The package does not ship the data the scripts read: 3.**
- None of the 23 is Stata-only, MATLAB-only or flagged as restricted data.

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
- `verify/formal/`: held-out evaluation code, frozen protocols, hashes and results. This is research harness code, kept as it was run. It expects a writable work root (the original machine paths by default; override with the environment variables at the top of each script, e.g. `VERIFY_INFRA_DIR`, `CODE_EVAL_WORK`, `VERIFY_LEAN_PROJECT`). The optional paid Lean translator (`model_fallback.py`) refuses all paid calls unless `KANCHAY_PAID_CAP_USD` is set.
- `api/`: minimal HTTP API (FastAPI).
- `platform/`, `web/`: local prototype of a review platform. Payments and identity are stubs.
- `third_party/`: reused code with licences.

Tests: `python3 -m unittest discover -s platform/tests` and the `web/tests` suite listed in `INTEGRATION.md`. Some internal identifiers (`rivendell_verify`, the `RIVENDELL_*` environment variables of the `web/` prototype, and the `ecc-research` contact in polite-pool User-Agent strings) still use earlier project names. They are kept for compatibility and will be renamed in a later release.
