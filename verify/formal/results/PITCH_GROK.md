# Kanchay: does a paper's code actually give the paper's numbers?

## Problem
Papers ship code and data, but almost nobody reruns them. When someone does, they rarely check, number by number, whether the rerun matches the shipped outputs and the paper. Agents can now run code. What's missing is an independent, auditable check of what a run actually produced.

## What Kanchay does
1. An agent runs the package in a sandbox. It installs dependencies and fixes paths and versions, but it is never allowed to write results.
2. Kanchay reads only what the run produced. It compares every regenerated output file with the shipped copy, number by number, and matches the produced numbers against the paper's tables, with a chance-rate test so a match by luck doesn't count.
3. Answers must cite a file and line that a script checks literally. Figure readings need a second, blind read that agrees.
4. It produces a badge with exact counts, plus an audit: code diffs, flagged hand-written values, and network hosts contacted.

The runner is model-agnostic: one provider interface, Claude today. An OpenAI-compatible endpoint plugs in with four environment variables (for Grok: `CB_PROVIDER=openai`, `CB_OAI_BASE=https://api.x.ai/v1`, `XAI_API_KEY`, `CB_AGENT_MODEL=<grok model>`). **No Grok run has been done yet (no key), so Grok's accuracy here is unknown.**

## Results (all from 14 Dec 2026 runs unless noted)
**CORE-Bench Hard, public test set (45 papers, official HAL grader, one run each)**
| System | Tasks correct |
|---|---|
| Kanchay checker + strong agent (claude-sonnet-5-5), new | **29/45 = 64.4%** (95% CI 50-77%); questions 48/79 |
| same, excluding 12 audit-flagged capsules | 24/33 |
| Kanchay with a small local model (Qwen 3.8 27B) + light Claude repair, 13 Dec | 1/45 = 2.2% |
| Leaderboard: Claude Code + Opus 4.5 | 77.8% |
| Leaderboard: Claude Code + Sonnet 4.5 | 62.2% |
Source: https://hal.cs.princeton.edu/corebench_hard. These setups are not like-for-like (different model, scaffold, no GPU or Docker, our own time limits, answers written by a citation-checked checker). The test answers are public, so contamination is possible. The jump from 2% to 64% comes from the strong runner, not the checker. The checker's job is to make sure what gets reported was actually produced.
Development was on the train split only. The code was frozen and reviewed before the single test run, and no capsule was rerun.

**Real replication packages (Zenodo), checked end to end**
- Network Goods (MS37335, deposit 21419250): 492/492 shipped output numbers regenerated and matched, and 126/126 paper-table numbers found (earlier run). Upload-to-badge demo portal works locally.
- With the strong runner on the b6c set of 25 packages (frozen targets; dev packages excluded). All 25 finished, one run each.
  - Shipped outputs compared on 6 packages. Fully matched on 4 (5248/5248, 522/522 flagged, 484/484, 87/87); 71/73 on one more (flagged); 20,768/25,098 (83%) on one.
  - Paper-table numbers found on at least half the targets with chance 10% or less: 10501336 23/25 (chance 4%), 8164175 and 8164394 140/187 (chance about 4%), 8173418 19/31 (chance 2%, flagged).
  - 14345393: 71/73 shipped numbers matched, and 147/199 paper-table numbers found (chance 21%). The agent had to define one missing mapping itself, and that is disclosed. Audit flagged.
  - 12683542: 89/175 paper-table numbers found (chance 14%), flagged. 7341147: 30/34 (chance 24%), flagged.
  - 10778925: 966/1042 paper numbers found, but chance is 48%, so weak evidence.
  - 6 packages regenerated nothing comparable. They need paid APIs, data that isn't shipped, or have no runnable pipeline.
  - 11 of 25 runs were audit-flagged.
Full table: verify/formal/results/PAPER_CHECK_ARM_C.md.

## What a lab gets by plugging it under its own agent
- Its agent (for example Grok) does the execution. Kanchay returns an independent, citation-checked verdict per paper, with an audit trail anyone can re-check.
- A badge with exact counts, not a vibe. "Could not run" is a valid, honest outcome.
- Guards against an agent "helping": hand-written numbers, code edits that add constants, copied outputs, and fetching published results all get flagged. The flags are coarse: 12 of 45 test capsules were flagged, mostly benign (installed libraries, version strings).

## X feature (concept, not built)
Someone posts a paper, and Grok replies with a badge: "Code rerun: 492/492 shipped numbers matched; 126/126 paper-table numbers found". The reply links to the audit page.
Realistic limits: it only works for papers with a public code and data package, a run takes minutes to an hour of sandboxed compute, and many packages need paid APIs, GPUs or restricted data. Those get "could not run", never a guess.

## Limits, plainly
- One stochastic run per capsule. The confidence interval is wide.
- Strong-runner numbers so far use Claude only. Grok is untested.
- The paper check has been shown in full on a handful of packages, not at scale.
- The network was open for installs (blocklist plus audit, no proxy).
- Total Claude spend for everything to date: about 70 USD.
