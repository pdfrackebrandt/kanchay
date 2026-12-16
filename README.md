<div align="center">

<p><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/logo-dark.png">
  <img src="docs/logo-light.png" alt="Kanchay" width="453">
</picture></p>

**Does a paper's code actually give the paper's numbers?**

[![Kanchay's page](https://img.shields.io/badge/page-rackebrandt.pe%2Fkanchay-5B3E8E)](https://rackebrandt.pe/kanchay/)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache--2.0-blue)](LICENSE)
[![Last commit](https://img.shields.io/github/last-commit/pdfrackebrandt/kanchay)](https://github.com/pdfrackebrandt/kanchay/commits/main)
[![GitHub stars](https://img.shields.io/github/stars/pdfrackebrandt/kanchay?style=social)](https://github.com/pdfrackebrandt/kanchay/stargazers)

[Kanchay's page](https://rackebrandt.pe/kanchay/) ·
[Quickstart](#quickstart) ·
[Results](RESULTS_DEC_2026.md) ·
[One page summary](verify/formal/results/PITCH_GROK.md) ·
[Integration guide](INTEGRATION.md) ·
[Report a bug](https://github.com/pdfrackebrandt/kanchay/issues/new)

| CORE-Bench Hard | Network Goods | Zenodo packages |
|:-:|:-:|:-:|
| **29/45 = 64.4%** of tasks correct with a strong runner (95% CI 50 to 77%) | **492/492** shipped output numbers and **126/126** paper table numbers reproduced | **4 of 6** packages with shipped outputs matched in full, up to 5,248 numbers |

</div>

Papers ship code and data, but almost nobody reruns them. Kanchay lets an agent rerun a replication package in a sandbox, then checks, number by number, that everything reported was really produced by the run.

## How it works

1. **Run.** An agent runs the package in a sandbox. It may install dependencies and fix paths, but it may never write results.
2. **Compare.** Kanchay reads only what the run produced. Each regenerated number is compared with the authors' shipped copy (relative tolerance 1e-6), then matched against the paper's tables with a chance rate test, so a lucky match does not count.
3. **Cite.** Every reported answer must cite a file and a line, and a script checks the citation literally. A figure reading needs a second, blind read that agrees.
4. **Report.** A badge with exact counts, and an audit anyone can recheck: code diffs, flagged hand written values and every network host contacted.

On top of that:

- **Stress tests.** After a rerun, Kanchay shuffles rows, rescales units, jitters values and plants a known effect. A table that does not respond was not computed from the data. Code verdicts: `reproduced`, `partial`, `failed`, `not-runnable`.
- **Maths.** It extracts theorems, checks symbolic claims with SymPy and attempts Lean 4 statements with Mathlib. A claim counts as proved only if the Lean statement is also judged faithful to the paper.
- **AI opinion** (optional, uncalibrated). Labelled opinion, not a forecast.

The runner is model agnostic: one provider interface, Claude today, or any OpenAI compatible endpoint through four environment variables. No Grok run has been done yet, so Grok's accuracy here is unknown.

## Read the numbers with these caveats

- The 64.4% was scored once, on frozen code. The test answers are public, 12 of the 45 tasks were audit flagged (24/33 without them), and the leaderboard comparison is not like for like. With the local model Qwen 3.8 27B the same test gave 1/45. See [RESULTS_DEC_2026.md](RESULTS_DEC_2026.md).
- Network Goods was used to build the tool, so it shows the pipeline works, not how accurate it is.
- 11 of the 25 Zenodo package runs were audit flagged, one of the four full matches among them. Read a flagged row's audit before trusting it: [PAPER_CHECK_ARM_C.md](verify/formal/results/PAPER_CHECK_ARM_C.md).
- On 40 held out replication packages run without the strong runner, none is a confirmed full replication yet (17 of 40 produce results, 23 could not run): [HELDOUT40_V4I5B.md](verify/formal/results/HELDOUT40_V4I5B.md).
- On 195 held out Lean claims, 0 were proved: [HELDOUT_V2_FINAL_22nov.md](verify/formal/results/HELDOUT_V2_FINAL_22nov.md).

## Quickstart

Needs Linux with `python3`, `bubblewrap`, `prlimit` (util-linux) and `poppler-utils`, plus network for the first pip install.

```
bash quickstart.sh
```

This runs two synthetic packages with known answers. The second writes its table by hand, so it matches its own shipped output, and the stress tests catch it:

```
ols_correct_py   verdict=reproduced  tier=reproduced+invariant  numbers=6 mismatches=0  metamorphic=passed  known_truth=recovered
hardcoded_py     verdict=reproduced  tier=reproduced  numbers=6 mismatches=0  metamorphic=failed  known_truth=not-recovered
```

For a real paper: `verify/run.sh paper.pdf path/to/package_dir_or_zip out_dir`. R packages need R and Lean needs Lean 4 + Mathlib (`verify/setup.sh` installs both). `verify/run.sh` executes untrusted code: use the built in bubblewrap sandbox or a throwaway machine.

## Map of the repository

| Path | What it is |
|---|---|
| [`verify/`](verify/README.md) | The checker: code rerun, output comparison, maths checks, sandbox, stress tests. |
| [`verify/portal/`](verify/portal/) | Upload to badge portal (PDF + package in, badge and audit certificate out). |
| [`verify/formal/`](verify/formal/) | Evaluation code, frozen protocols and hashes, kept as run. `v5/` is the CORE-Bench runner and checker, `v6/` the strong runner arm and paper check. Older `v2` to `v4*` folders are history. |
| [`verify/formal/results/`](verify/formal/results/README.md) | Recorded results. Start with its index. |
| [`RESULTS_DEC_2026.md`](RESULTS_DEC_2026.md) | December 2026 results and caveats. |
| [`verify/demo/measuring_markets/`](verify/demo/measuring_markets/) | Saved Network Goods report. |
| [`api/`](api/), [`platform/`](platform/), [`web/`](web/) | HTTP API and local review platform prototype. |
| [`docs/`](docs/README.md) | Specs and plans (index inside). |
| [`AGENTS.md`](AGENTS.md) | Entry point and rules for agents. |
| [`INTEGRATION.md`](INTEGRATION.md) | HTTP API, Docker and badge spec. |

## What is not in this repository

Paper text for the Lean evaluation (replaced by a sha256 stub plus arXiv id), the wider research programme and its private ledgers, model transcripts, and per-task run logs and benchmark capsules. Result files show `/work/...` paths instead of the build machine's layout. Some internal names (`rivendell_verify`, `RIVENDELL_*`) are kept for compatibility.

Licence: Apache-2.0 ([`LICENSE`](LICENSE), [`NOTICE`](NOTICE)).
