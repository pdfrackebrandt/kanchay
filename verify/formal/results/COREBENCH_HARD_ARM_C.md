# CORE-Bench Hard public test set: arm C (strong runner under the Kanchay checker), 14 Dec 2026

New system, reported next to arms A/B of 13 Dec (unchanged: B 1/45 = 2.22%, A 0/45). Official HAL auto-grader (v5/score_corebench.py, unchanged), pass@1, one run per capsule.
Frozen code: v6/FROZEN_ARM_C_HASHES.json set_sha256 d55a819a654f... (EG round 7, amendment C1). Answers frozen before scoring: sha256_of_hashes d683007c4473...

| | Result |
|---|---|
| Tasks correct (headline) | **29/45 = 64.4%** (Wilson 95%: 49.8%-76.8%) |
| Non-GPU tasks | 24/37 |
| Questions | 48/79 (text 18/33, figure 30/46) |
| Excluding the 12 audit-flagged capsules | 24/33 |
| Infra errors / reruns | 0 / 0 |
| Agent cost (sum of agent calls) | 11.11 USD; checker (Sonnet text + vision double-read) extra; ledger total 69.88 USD after the run |

Setup: agent = claude-sonnet-5-5 with one bash tool in a bwrap sandbox (network on for installs, benchmark/paper hosts blocked), 60 min / 70 turns per capsule, CPU only, 4 lanes.
Answers are written by Kanchay's checker (citation-checked against files the run produced; figure answers need a blind second vision read that agrees), not by the agent.

Audit flags (12 capsules: 5 correct, 7 wrong): code files that gained decimal literals (mostly pip/R libraries installed inside the capsule, version strings, or author scripts the agent copied into a new folder with constants such as 1.96), network hosts outside the install allow-list (zenodo.org in capsule-9911222, a university data host in capsule-8234136; both tasks wrong), and one micromamba command. A spot check of the 5 flagged correct capsules found author code and installed libraries, no hand-written answers. The audit is a coarse filter, not proof.

Ablation (agent's own answers, "C-direct"): only 10 agents filled own_answers and 0 scored correct; the key format was not checked, so this says nothing either way about the checker's added value.

## Published leaderboard (https://hal.cs.princeton.edu/corebench_hard, read 13 Dec 2026)
| Entry | Accuracy |
|---|---|
| Claude Code + Claude Opus 4.5 | 77.78% (95.5% after manual regrading) |
| Claude Code + Claude Sonnet 4.5 | 62.22% |
| CORE-Agent + Claude Opus 4.1 | 51.11% |

Not like-for-like: different model (claude-sonnet-5-5), scaffold, environment (no Docker, no GPU, our time caps), answers written by a checker, and the test answers are public (contamination possible). One stochastic run; the interval is wide.
Deviations: see v6/PLAN_ARM_C.md amendments C1-C3 (lane-0 tail split into single-capsule processes, no capsule started twice; RAM env tmpfs near full at times).
