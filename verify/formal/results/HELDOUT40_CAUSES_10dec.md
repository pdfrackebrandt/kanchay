# Held-out 40: cause of every non-replication (10 Dec 2026, from run logs only)

Sources: `results/code_heldout_b3_code-v4infra3`, `results/code_heldout_b4_code-v4infra4`, `results/code_heldout_b5_code-v4infra4`
(`<id>.json` outcome, `<id>.code_check.json` run tails and pre-install log). Read for failure categories only; no output
values were used to design fixes. Outcomes: 0 replicated, 11 partial, 2 failed, 27 could-not-run.

## Could-not-run (27)

| batch | id | first blocking error (category) | class | v4i5 lever |
|---|---|---|---|---|
| b3 | 10601297 | Python `rpy2` not importable | Python-R bridge not built | Z7 (R on PATH / R_HOME for builds) |
| b3 | 10724847 | R package not on CRAN (GitHub-only), runtime CRAN script without mirror | R package not on CRAN | Z1 |
| b3 | 10871241 | PSOCK workers die (`error reading from connection`) | parallel workers killed (box OOM period 23 Nov) | rerun with free RAM (no code change) |
| b3 | 10957107 | forked future worker dies | parallel workers killed (box OOM period) | rerun with free RAM |
| b3 | 12637091 | missing output folder; package-local R package; later file from failed step | output dir + bundled package | Y1, Y2 (in v4i4; b3 ran v4i3) |
| b3 | 12674972 | README placeholder argument; scikit-learn API drift despite pins | placeholder + pins not isolated | Y6 (v4i4); pins: not fixed |
| b3 | 12789158 | R package not on CRAN (GitHub-only) | R package not on CRAN | Z1 |
| b3 | 13323460 | script timeout | compute budget | none (budget unchanged) |
| b3 | 13350919 | package-local Python module not importable | local module | Y5 (v4i4) |
| b3 | 14040733 | script timeout | compute budget | none |
| b3 | 14946864 | script timeout | compute budget | none |
| b3 | 15171317 | R package with system dependencies failed to build | source build / system libs | Z5, Z6 |
| b3 | 15597345 | input data files not shipped | data not in package | none (truly incomplete) |
| b3 | 16963156 | writing into a missing output folder | output dir | Y1 (v4i4) |
| b3 | 18967487 | archived CRAN package not installed | R package not on CRAN | Z1 |
| b3 | 8423395 | Python package source build: C header missing | build headers | Z7 |
| b4 | 13742789 | `sys.frame(1)$ofile` script-directory idiom outside source() | script-path idiom | Z4 |
| b4 | 15349753 | package failed to load (version clash between libraries) | library mix | Z2 |
| b4 | 18420142 | `namespace dplyr 1.1.4 is already loaded, but >= 1.2.0 is required` | library mix | Z2 |
| b4 | 20079094 | absolute author-machine data path (Windows) | author path | none this round |
| b4 | 8170197 | `dev.copy2pdf`: can only print from a screen device | non-interactive graphics | Z3 |
| b4 | 8372384 | `if (is.na(s))`: condition has length > 1 inside a table package | R-version behaviour change | none |
| b5 | 16270303 | raw input file not shipped (later steps depend on it) | data not in package | none |
| b5 | 16761115 | package with system libraries failed to build, runtime install refused | source build / system libs | Z5, Z6 |
| b5 | 16924797 | `libjvm.so` missing (Java bridge) | system library | Z6 |
| b5 | 18890696 | R package not on CRAN; later scripts miss objects | R package not on CRAN | Z1 |
| b5 | 22643167 | script timeout | compute budget | none |

Summary of the 27: environment / installation 16 (R package not on CRAN 4, source build or system library 4, library mix 2,
Python build / bridge 2, script idioms or graphics 2, already fixed in v4i4 but b3 ran v4i3 3 [one also needs a
bundled package], parallel workers killed during the OOM period 2 [counted here]), compute timeouts 4, data not shipped 2,
author-machine path 1, R-version behaviour change 1, placeholder plus unisolated pins 1.

## Failed (2)

| batch | id | detail | class |
|---|---|---|---|
| b3 | 12811612 | notebooks ran; match share 0.52 against shipped outputs | numbers differ (versions / randomness) |
| b4 | 20079600 | notebooks ran; numbers differ widely from shipped outputs | numbers differ |

## Partial (11)

| batch | id | detail | class |
|---|---|---|---|
| b3 | 14009344 | ran; no shipped outputs and no regenerated decimals to match | nothing comparable |
| b3 | 15042114 | same | nothing comparable |
| b3 | 15851727 | same | nothing comparable |
| b4 | 15698351 | same | nothing comparable |
| b4 | 8170048 | same | nothing comparable |
| b5 | 17490923 | same | nothing comparable |
| b5 | 18348137 | same | nothing comparable |
| b4 | 19670063 | match share 0.92 | numbers partly differ |
| b4 | 21486584 | match share 0.97 | numbers partly differ |
| b5 | 24358451 | match share 0.994; earlier audit: only a table generator's version/date header differs | volatile metadata (Z11) |
| b4 | 8095574 | all 198 compared numbers match, but some scripts failed (a CRAN package failed to build from source; sub-scripts run alone) | source build (Z5) + entry order |
