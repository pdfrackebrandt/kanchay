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
[Quickstart](#quickstart) ·
[Results](RESULTS_DEC_2026.md) ·
[Pitch](verify/formal/results/PITCH_GROK.md) ·
[Integration guide](INTEGRATION.md) ·
[Report a bug](https://github.com/pdfrackebrandt/kanchay/issues/new)

| CORE-Bench Hard, strong-runner arm | *Network Goods* (development paper) | Model-agnostic runner |
|:-:|:-:|:-:|
| **29 / 45 = 64.4%** of tasks correct (95% CI 50-77%) | **492 / 492** shipped outputs and **126 / 126** paper-table numbers reproduced | Claude today, any OpenAI-compatible endpoint. **Grok untested.** |

</div>

An agent runs a paper's code, and Kanchay checks whether the paper's claims hold. Give it a paper (PDF) and, optionally, its replication package. It returns a mechanical report:

- **Code.** Reruns the package (R or Python) in a sandbox with no network and compares every regenerated number with the outputs the authors shipped (relative tolerance 1e-6). Then it stress-tests the result (shuffled rows, rescaled units, jittered data, planted effect) to catch outputs that do not depend on the data. Verdicts: `reproduced`, `partial`, `failed`, `not-runnable`.
- **Maths.** Extracts theorems, checks symbolic claims with sympy and attempts Lean 4 + Mathlib statements. A claim counts as proved only if the Lean statement is also judged faithful to the paper.
- **AI opinion (optional, uncalibrated).** Labelled opinion, not a forecast.

## Read the numbers with these caveats

- The 64.4% was scored once, on frozen code. The test answers are public, 12 of the 45 tasks were audit-flagged (24/33 without them), and the leaderboard comparison is not like-for-like. With the local model Qwen 3.8 27B the same test gave 1/45. See [RESULTS_DEC_2026.md](RESULTS_DEC_2026.md).
- Network Goods was used to build the tool, so it shows the pipeline works, not how accurate it is.
- On 40 held-out replication packages, none is a confirmed full replication yet (17 of 40 produce results, 23 could not run): [HELDOUT40_V4I5B.md](verify/formal/results/HELDOUT40_V4I5B.md).
- On 195 held-out Lean claims, 0 were proved: [HELDOUT_V2_FINAL_22nov.md](verify/formal/results/HELDOUT_V2_FINAL_22nov.md).

## Quickstart

Needs Linux with `python3`, `bubblewrap`, `prlimit` (util-linux) and `poppler-utils`, plus network for the first pip install.

```
bash quickstart.sh
```

This runs two synthetic packages with known answers. The second writes a hard-coded table, so it matches its own shipped output, and the stress tests catch it:

```
ols_correct_py   verdict=reproduced  tier=reproduced+invariant  numbers=6 mismatches=0  metamorphic=passed  known_truth=recovered
hardcoded_py     verdict=reproduced  tier=reproduced  numbers=6 mismatches=0  metamorphic=failed  known_truth=not-recovered
```

For a real paper: `verify/run.sh paper.pdf path/to/package_dir_or_zip out_dir`. R packages need R and Lean needs Lean 4 + Mathlib (`verify/setup.sh` installs both). `verify/run.sh` executes untrusted code: use the built-in bubblewrap sandbox or a throwaway machine.

## Map of the repository

| Path | What it is |
|---|---|
| [`verify/`](verify/README.md) | The checker: code rerun, output comparison, maths checks, sandbox, stress tests. |
| [`verify/portal/`](verify/portal/) | Upload-to-badge portal (PDF + package in, badge and audit certificate out). |
| [`verify/formal/`](verify/formal/) | Evaluation code, frozen protocols and hashes, kept as run. `v5/` is the CORE-Bench runner and checker, `v6/` the strong-runner arm and paper check. Older `v2`-`v4*` folders are history. |
| [`verify/formal/results/`](verify/formal/results/README.md) | Recorded results. Start with its index. |
| [`RESULTS_DEC_2026.md`](RESULTS_DEC_2026.md) | December 2026 results and caveats. |
| [`verify/demo/measuring_markets/`](verify/demo/measuring_markets/) | Saved Network Goods report. |
| [`api/`](api/), [`platform/`](platform/), [`web/`](web/) | HTTP API and local review-platform prototype. |
| [`docs/`](docs/README.md) | Specs and plans (index inside). |
| [`AGENTS.md`](AGENTS.md) | Entry point and rules for agents. |
| [`INTEGRATION.md`](INTEGRATION.md) | HTTP API, Docker and badge spec. |

## What is not in this repository

Paper text for the Lean evaluation (replaced by a sha256 stub plus arXiv id), the wider research programme and its private ledgers, model transcripts, and per-task run logs and benchmark capsules. Result files show `/work/...` paths instead of the build machine's layout. Some internal names (`rivendell_verify`, `RIVENDELL_*`) are kept for compatibility.

Licence: Apache-2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
