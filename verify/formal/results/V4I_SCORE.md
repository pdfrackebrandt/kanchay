# code-v4infra: rerun after infrastructure fixes (held-out public data, n=29)

Disclosed rerun; NOT a clean held-out estimate (fixes chosen from v2 held-out error classes). Frozen v2 unchanged.

Scored 29, pending 0. Full replications of the paper's own numbers (blind hand check): 0 of 29 (Wilson 0-12%).

| Outcome | v4infra n (Wilson 95%) |
|---|---|
| replicated | 1 (1-17%) |
| partial | 11 (23-56%) |
| failed | 1 (1-17%) |
| could-not-run | 16 (38-72%) |

| Package | Batch | v2 | v4infra | Cause / reason | Numbers vs shipped | Paper decimals | Signals | Hand check |
|---|---|---|---|---|---|---|---|---|
| 21983902 | b1 | partial | could-not-run | crash | 0 | 0/78 | E8 pins |  |
| 22819480 | b1 | partial | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 |  |  |
| 22144388 | b1 | could-not-run | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 | E8 pins |  |
| 18763475 | b1 | partial | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 |  |  |
| 18946845 | b1 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 18825708 | b1 | could-not-run | could-not-run | crash | 0 | 62/110 |  |  |
| 18760575 | b1 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 17834787 | b1 | could-not-run | could-not-run | missing data | 0 | 0/0 |  |  |
| 14792036 | b2 | could-not-run | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 |  |  |
| 14156677 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 10913062 | b2 | could-not-run | replicated | all 23 regenerated numbers match the shipped outputs | 23 | 0/0 | E7 julia | Automated 'replicated' = 23 notebook cell numbers match the shipped notebook out |
| 10693520 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 8226636 | b2 | partial | partial | match share 1.0 | 8 | 4/4 |  |  |
| 7379460 | b2 | partial | could-not-run | crash | 0 | 0/0 |  |  |
| 7502048 | b2 | partial | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 |  |  |
| 7459498 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 | v4 error-driven install |  |
| 7075310 | b2 | could-not-run | could-not-run | missing data | 0 | 0/0 |  |  |
| 6861907 | b2 | failed | failed | match share 0.8906 against shipped outputs | 128 | 0/27 |  |  |
| 5715212 | b2 | could-not-run | could-not-run | missing data | 0 | 0/0 |  |  |
| 5529688 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 4266119 | b2 | could-not-run | partial | match share 1.0 | 20 | 0/20 | E7 julia |  |
| 22085713 | b2 | partial | partial | match share 0.9977 | 1745 | 0/1496 |  |  |
| 14171433 | b2 | could-not-run | could-not-run | crash | 0 | 0/2398 |  |  |
| 24113303 | b2 | could-not-run | partial | match share 1.0 | 8703 | 6/8481 | E8 pins |  |
| 24021488 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 | E8 pins |  |
| 23717327 | b2 | could-not-run | could-not-run | crash | 0 | 0/0 |  |  |
| 22114729 | b2 | could-not-run | could-not-run | crash | 0 | 0/29 |  |  |
| 21527658 | b2 | partial | partial | match share 1.0 | 294 | 0/0 |  |  |
| 21522732 | b2 | could-not-run | partial | ran, but 0 of 0 regenerated decimals found in the paper text (no shipp | 0 | 0/0 | E8 pins |  |
