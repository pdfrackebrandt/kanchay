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

## More replication packages (interim)

A strong runner was also put in front of the checker on 25 Zenodo replication packages. 24 of 25 have finished.
- Shipped outputs fully matched: 5248/5248, 522/522, 484/484 and 87/87 on four packages; 71/73 on one more (audit-flagged).
- Paper-table numbers found well above the chance rate: 140/187 (chance about 4%) on two packages, and 23/25 (chance 4%) on one.
- Many packages produced nothing to compare. They need paid model APIs, data that is not shipped, or have no runnable pipeline.

These counts are interim and will be updated when the last package finishes.

## Models and Grok

The runner is model-agnostic. It uses one provider interface: Claude today, or any OpenAI-compatible endpoint through environment variables. Grok has not been run yet, so its accuracy here is unknown.

The strong-runner code and the full per-task records are not in this repository yet.
