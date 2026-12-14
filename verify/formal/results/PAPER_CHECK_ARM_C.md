# Paper check with a strong runner (arm C agent, claude-sonnet-5-5) on the b6c set (14 Dec 2026)

Agent runs the deposited replication package; Kanchay compares regenerated shipped outputs number by number (rtol 1e-6) and produced numbers to frozen paper-table targets (chance rate = how often random decoys of the same format hit). One run per package. Flagged = audit found copied/touched files, value-writing commands or code edits that add decimal literals (executed notebooks saved in place also trigger it); read the per-package audit before trusting a flagged row.

| id | shipped numbers matched | paper targets found | chance rate | flagged | wall s |
|---|---|---|---|---|---|
| 10043170 | 5248/5248 | 0/172 | 0.0 |  | 103 |
| 10070506 | none compared | 3/57 | 0.0158 | yes | 3541 |
| 10230839 | none compared | 3/278 | 0.0146 |  | 1659 |
| 10397730 | none compared | 2/23 | 0.1043 | yes | 2484 |
| 10402443 | none compared | 0/31 | 0.0 |  | 1307 |
| 10455716 | none compared | 0/11 | 0.0 | yes | 132 |
| 10501336 | none compared | 23/25 | 0.044 |  | 18 |
| 10527304 | none compared | 7/13 | 0.5154 | yes | 2526 |
| 10557102 | 87/87 | 0/27 | 0.0 |  | 6 |
| 10778925 | 20768/25098 | 966/1042 | 0.4827 |  | 2208 |
| 10875176 | none compared | 0/478 | 0.0 |  | 1158 |
| 12683542 | none compared | 89/175 | 0.1434 | yes | 811 |
| 13625384 | none compared | 0/108 | 0.0 |  | 21 |
| 13760371 | none compared | 1/212 | 0.0038 |  | 619 |
| 14287744 | none compared | 0/257 | 0.0 |  | 11 |
| 14345393 | 71/73 | 147/199 | 0.2143 | yes | 83 |
| 7341147 | none compared | 30/34 | 0.2441 | yes | 782 |
| 7596700 | 522/522 | 0/27 | 0.0 | yes | 44 |
| 7626150 | none compared | 1/12 | 0.1083 |  | 676 |
| 8164175 | none compared | 140/187 | 0.0358 |  | 28 |
| 8164394 | none compared | 140/187 | 0.042 |  | 28 |
| 8173418 | none compared | 19/31 | 0.0242 | yes | 62 |
| 8252172 | none compared | 0/12 | 0.0 | yes | 39 |
| 8277864 | 484/484 | 0/21 | 0.0452 |  | 62 |
| 8383385 | none compared | 13/129 | 0.0934 | yes | 3512 |

Dev packages (used to build the tool, not evaluation): 13732512 shipped 0/0, paper None/0; 14968870 shipped 0/0, paper None/0; 16895137 shipped 33/33, paper None/0; 21419250 shipped 492/492, paper 75/163
