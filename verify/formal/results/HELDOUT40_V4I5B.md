# Held-out 40: frozen result vs code-v4infra5b rerun (sensitivity analysis, not pooled)

Fix classes were chosen after seeing these packages' failure categories, so this rerun is not an out-of-sample estimate.

| outcome | frozen (v4i3/v4i4) | v4i5b rerun (raw) | v4i5b headline rule |
|---|---|---|---|
| replicated | 0 | 1 | 0 |
| partial | 11 | 13 | 14 |
| failed | 2 | 3 | 3 |
| could-not-run | 27 | 23 | 23 |
| pending | 0 | 0 | 0 |

Headline rule: a replicated label that has mismatches without Z11 counts as partial until a blind hand check; so does a disk-guard skip. Every replicated label still needs a blind hand check before it counts as a full replication.

| batch | id | frozen | v4i5b | headline | flags | reason |
|---|---|---|---|---|---|---|
| b3 | 10601297 | could-not-run | failed | failed |  | match share 0.5 against shipped outputs |
| b3 | 10724847 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 10871241 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 10957107 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 12637091 | could-not-run | could-not-run | could-not-run | z2:dplyr | runs failed and produced nothing comparable |
| b3 | 12674972 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 12789158 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 12811612 | failed | failed | failed |  | match share 0.5193 against shipped outputs |
| b3 | 13323460 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 13350919 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 14009344 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b3 | 14040733 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 14946864 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 15042114 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b3 | 15171317 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 15597345 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 15851727 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b3 | 16963156 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 18967487 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b3 | 8423395 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b4 | 13742789 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b4 | 15349753 | could-not-run | partial | partial | z2:dplyr | ran, but 0 of 11087 regenerated decimals found in the paper text (no shipped out |
| b4 | 15698351 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b4 | 18420142 | could-not-run | could-not-run | could-not-run | z2:dplyr | runs failed and produced nothing comparable |
| b4 | 19670063 | partial | partial | partial |  | match share 0.959 |
| b4 | 20079094 | could-not-run | could-not-run | could-not-run | z10_substitution | runs failed and produced nothing comparable |
| b4 | 20079600 | failed | failed | failed |  | match share -0.9689 against shipped outputs |
| b4 | 21486584 | partial | partial | partial |  | match share 0.9798 |
| b4 | 8095574 | partial | partial | partial | z10_substitution | match share 1.0 |
| b4 | 8170048 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b4 | 8170197 | could-not-run | partial | partial |  | ran, but 0 of 81 regenerated decimals found in the paper text (no shipped output |
| b4 | 8372384 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b5 | 16270303 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b5 | 16761115 | could-not-run | partial | partial | z1:wildrwolf z2:dplyr | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b5 | 16924797 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b5 | 17490923 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b5 | 18348137 | partial | partial | partial |  | ran, but 0 of 0 regenerated decimals found in the paper text (no shipped outputs |
| b5 | 18890696 | could-not-run | could-not-run | could-not-run | z10_substitution | runs failed and produced nothing comparable |
| b5 | 22643167 | could-not-run | could-not-run | could-not-run |  | runs failed and produced nothing comparable |
| b5 | 24358451 | partial | replicated | partial | z11_only | all 2239 regenerated numbers match the shipped outputs |
