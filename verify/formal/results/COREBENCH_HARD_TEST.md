# CORE-Bench Hard public test set: Kanchay results (13 Dec 2026)

Official HAL auto-grader (v5/score_corebench.py), pass@1. A task counts only if all its questions are correct. Frozen runner sha256 789c8fa41eec...

| Arm | Task accuracy (headline) | Non-GPU | Question accuracy | Text questions | Figure questions | Python tasks | R tasks |
|---|---|---|---|---|---|---|---|
| B: Qwen 3.8 27B + Claude Sonnet/Opus repair, Claude vision | **1/45 = 2.22%** | 1/37 | 3/79 = 3.80% | 2/33 | 1/46 | 1/22 | 0/23 |
| A: open model only (Claude off) | **0/45 = 0.00%** | 0/37 | 1/79 = 1.27% | 1/33 | 0/46 | 0/22 | 0/23 |

## Published leaderboard (https://hal.cs.princeton.edu/corebench_hard, read 13 Dec 2026)

| Entry | Accuracy |
|---|---|
| Claude Code + Claude Opus 4.5 | 77.78% (95.5% after manual regrading) |
| Claude Code + Claude Sonnet 4.5 | 62.22% |
| CORE-Agent + Claude Opus 4.1 | 51.11% |
| Claude Code + Claude Sonnet 4 | 46.67% |

Comparison is not equivalent: different model, scaffold, environment, caps, and public-answer contamination.

## Infrastructure-error reruns (amendment A6, before ground truth was read)

Arm B: 9 capsules hit lane-collision infrastructure errors from operator-added lanes (3301293, 3418007, 4252248, 5136217, 6003668, 9240688, 9832712, 0851068, 1900704). Arm A had 9 venv-creation errors that were not collisions (0504157, 1724988, 2708693, 2804717, 3262218, 4299879, 7186268, 9240688, 9911222) plus 9670283, whose download hung. All 19 were rerun once on frozen code; none ended in an infrastructure error again; none became a correct task (B 9240688 got 1 of 2 questions). Original error dirs are kept in /work/corebench_work/test/_collided/.

## Per-task rows

### Arm B

| capsule | lang | GPU | task correct | text | figure | rerun | status |
|---|---|---|---|---|---|---|---|
| capsule-0504157 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-0851068 | Python | yes | no | 0/1 | 0/0 | yes | answered 0/1 |
| capsule-0921079 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-1175539 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-1394704 | R |  | no | 0/1 | 0/1 |  | answered 0/2 |
| capsule-1624349 | Python |  | yes | 1/1 | 1/1 |  | answered 2/2 |
| capsule-1724988 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-1900704 | Python |  | no | 0/0 | 0/1 | yes | answered 0/1 |
| capsule-2345790 | R |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-2414499 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-2708693 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-2804717 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-2816027 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3262218 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3301293 | Python | yes | no | 0/1 | 0/1 | yes | answered 0/2 |
| capsule-3418007 | Python |  | no | 0/1 | 0/1 | yes | answered 0/2 |
| capsule-3449234 | Python | yes | no | 0/2 | 0/1 |  | answered 0/3 |
| capsule-3593259 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3639589 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3821950 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-3849634 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-4180912 | Python |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-4252248 | R |  | no | 0/0 | 0/1 | yes | answered 0/1 |
| capsule-4299879 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-4671827 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-4728591 | R |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-4933686 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-5136217 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-5507257 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-6003668 | Python | yes | no | 0/1 | 0/0 | yes | answered 0/1 |
| capsule-6049678 | Python |  | no | 0/3 | 0/0 |  | answered 0/3 |
| capsule-7186268 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-7716865 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-8234136 | Python |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-8536428 | Python | yes | no | 0/8 | 0/0 |  | answered 0/8 |
| capsule-8807709 | Python |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-9052293 | Python |  | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-9054015 | R |  | no | 1/1 | 0/1 |  | answered 1/2 |
| capsule-9137200 | Python |  | no | 0/3 | 0/0 |  | answered 0/3 |
| capsule-9240688 | R |  | no | 0/1 | 0/1 | yes | answered 1/2 |
| capsule-9641396 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-9660931 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-9670283 | Python | yes | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-9832712 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-9911222 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |

### Arm A

| capsule | lang | GPU | task correct | text | figure | rerun | status |
|---|---|---|---|---|---|---|---|
| capsule-0504157 | R |  | no | 0/0 | 0/1 | yes | answered 0/1 |
| capsule-0851068 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-0921079 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-1175539 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-1394704 | R |  | no | 0/1 | 0/1 |  | answered 0/2 |
| capsule-1624349 | Python |  | no | 0/1 | 0/1 |  | answered 0/2 |
| capsule-1724988 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-1900704 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-2345790 | R |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-2414499 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-2708693 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-2804717 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-2816027 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3262218 | R |  | no | 0/0 | 0/1 | yes | answered 0/1 |
| capsule-3301293 | Python | yes | no | 0/1 | 0/1 |  | answered 0/2 |
| capsule-3418007 | Python |  | no | 0/1 | 0/1 |  | answered 0/2 |
| capsule-3449234 | Python | yes | no | 0/2 | 0/1 |  | answered 0/3 |
| capsule-3593259 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3639589 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-3821950 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-3849634 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-4180912 | Python |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-4252248 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-4299879 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-4671827 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-4728591 | R |  | no | 0/2 | 0/0 |  | answered 0/2 |
| capsule-4933686 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-5136217 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-5507257 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-6003668 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-6049678 | Python |  | no | 0/3 | 0/0 |  | answered 0/3 |
| capsule-7186268 | R |  | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-7716865 | R |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-8234136 | Python |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-8536428 | Python | yes | no | 0/8 | 0/0 |  | answered 0/8 |
| capsule-8807709 | Python |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-9052293 | Python |  | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-9054015 | R |  | no | 1/1 | 0/1 |  | answered 1/2 |
| capsule-9137200 | Python |  | no | 0/3 | 0/0 |  | answered 0/3 |
| capsule-9240688 | R |  | no | 0/1 | 0/1 | yes | answered 0/2 |
| capsule-9641396 | Python |  | no | 0/0 | 0/1 |  | answered 0/1 |
| capsule-9660931 | Python | yes | no | 0/1 | 0/0 |  | answered 0/1 |
| capsule-9670283 | Python | yes | no | 0/0 | 0/2 | yes | answered 0/2 |
| capsule-9832712 | R |  | no | 0/0 | 0/2 |  | answered 0/2 |
| capsule-9911222 | R |  | no | 0/0 | 0/1 | yes | answered 0/1 |

