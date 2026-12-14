# Results, December 2026

The idea: an agent runs a paper's code, and Kanchay checks whether the paper's claims hold.

## CORE-Bench Hard (public test set, 45 papers, official HAL grader)

A task counts only if all its questions are correct. Each system ran once per task.

| System | Tasks correct |
|---|---|
| Kanchay checker with a strong agent runner (Claude Sonnet 5.5), 14 Dec 2026 | **29/45 = 64.4%** (95% CI 50-77%); 48/79 questions |
| Kanchay with the local model Qwen 3.8 27B and light Claude repair, 13 Dec 2026 | 1/45 = 2.2% |
| Kanchay with the local model only, 13 Dec 2026 | 0/45 |
| Leaderboard: Claude Code + Claude Opus 4.5 | 77.78% |
| Leaderboard: Claude Code + Claude Sonnet 4.5 | 62.22% |

Leaderboard source: https://hal.cs.princeton.edu/corebench_hard (read 13 Dec 2026).

Caveats:
- The comparison with the leaderboard is not like-for-like. The model, the agent setup and the environment differ (no GPU or Docker here, our own time limits), and in our run the answers are written by a citation-checking step, not by the agent.
- The test answers are public, so a model may have seen them during training.
- The strong-runner code was developed on the training split only, reviewed, and frozen before the single test run. No task was rerun.
- The rise from 2% to 64% comes from the stronger runner. The checker's role is to make sure each reported answer was actually produced by the run: every answer must cite a file and line, and a script checks the citation.
- An audit flagged 12 of the 45 tasks for commands or code edits that could add numbers by hand. Most flags were harmless (installed libraries, version strings). Without the flagged tasks the score is 24/33.

## Network Goods (Zenodo 21419250)

Rerunning the replication package reproduced **492/492** shipped output numbers and **126/126** numbers from the paper's tables. This paper was used during development, so it shows that the pipeline works, not how accurate it is.

## More replication packages (final, 25 of 25)

A strong runner was put in front of the checker on 25 Zenodo replication packages (the b6c set). All 25 finished, one run each. Per-package table: [verify/formal/results/PAPER_CHECK_ARM_C.md](verify/formal/results/PAPER_CHECK_ARM_C.md).
- Shipped outputs compared on 6 packages. Fully matched on 4: 5248/5248, 522/522 (audit-flagged), 484/484, 87/87. One more matched 71/73 (audit-flagged), and one matched 20,768/25,098 (83%).
- Paper-table numbers found on at least half the targets, with a chance rate of 10% or less: 4 packages. 140/187 (chance about 4%) on two packages, 23/25 (chance 4%) on one, and 19/31 (chance 2%, audit-flagged) on one.
- Other packages found paper numbers, but close to or below their chance rate, or at a low share (for example 966/1042 found, but chance 48%).
- 6 packages produced nothing comparable. They need paid model APIs, data that is not shipped, or have no runnable pipeline.
- 11 of 25 runs were audit-flagged (copied or touched files, value-writing commands, or code edits adding decimal literals). Read the per-package audit before trusting a flagged row.

## Models and Grok

The runner is model-agnostic. It uses one provider interface: Claude today, or any OpenAI-compatible endpoint through environment variables. Grok has not been run yet, so its accuracy here is unknown.

The strong-runner code is in verify/formal/v6/, and the scored CORE-Bench results are in verify/formal/results/COREBENCH_HARD_ARM_C.md. Per-task run logs and the benchmark capsules are not included.
