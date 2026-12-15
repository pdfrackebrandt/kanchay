# Results index

Files that matter for a first read:

| File | What it is |
|---|---|
| [PITCH_GROK.md](PITCH_GROK.md) | One-page pitch: problem, what Kanchay does, results, limits. |
| [COREBENCH_HARD_ARM_C.md](COREBENCH_HARD_ARM_C.md) | CORE-Bench Hard test, strong-runner arm C: 29/45 = 64.4%, with audit flags and caveats. Details in the .json. |
| [COREBENCH_HARD_TEST.md](COREBENCH_HARD_TEST.md) | CORE-Bench Hard test, earlier arms: B 1/45, A 0/45, and the leaderboard table. |
| [PAPER_CHECK_ARM_C.md](PAPER_CHECK_ARM_C.md) | Strong runner on 25 Zenodo replication packages: shipped-output and paper-table match counts per package. All 25 runs finished (final, one run each). Shipped outputs fully matched on 4 packages, and paper-table numbers were found well above chance on 4. 11 of the 25 runs were audit-flagged; see [RESULTS_DEC_2026.md](../../../RESULTS_DEC_2026.md). |
| [B6C_V52_RESULTS.md](B6C_V52_RESULTS.md) | Earlier Kanchay runner on the same b6c packages, for comparison. |
| [HELDOUT40_V4I5B.md](HELDOUT40_V4I5B.md) | Earlier held-out run on 40 packages, with causes of failures. |

Everything else in this folder (other score files, eligibility and screening files, per-package result folders, hand checks, negative sweeps) is internal history from earlier versions. It is kept for the record and is not needed to understand the current results.

Related, outside this folder: the Network Goods demo report is [verify/demo/measuring_markets/report.md](../../demo/measuring_markets/report.md). The 126/126 paper-table count for Network Goods is recorded in PITCH_GROK.md; the portal job report that produced it is local only (verify/portal/data is gitignored).
