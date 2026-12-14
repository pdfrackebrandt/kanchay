# Arm C: strong runner under the Kanchay checker (14 Dec 2026, protocol written before any test-set run of arm C)

Status: protocol for review (Elephant-Goldfish round 7). Arms A and B (13 Dec, frozen f96c5b76…, scored 1/45 and 0/45) stay exactly as reported; arm C is a NEW system reported next to them.

## Question
Does Kanchay's checker become useful once a strong agent does the execution? Thesis being tested: "a strong agent runs the code; Kanchay checks what the run produced".

## System
- Runner (new, verify/formal/v6/agent_corebench.py): an agentic loop with one tool, bash, driven by a provider interface.
  Default provider: Anthropic API, model claude-sonnet-5-5 (no other model in the loop). A pluggable OpenAI-compatible provider (e.g. an xAI endpoint
  set by env vars CB_PROVIDER=openai, CB_OAI_BASE, CB_OAI_KEY_ENV, CB_AGENT_MODEL) exists but is NOT used in any reported number (no key).
- The agent gets the official HAL Hard prompt content (task_prompt and the question keys), the file list and the README. It may install
  packages (network on inside the sandbox), fix paths/versions, switch GPU to CPU, and edit code to make it run. It is told never to write or print result values
  and never to fetch published results. Hosts of the benchmark/capsule sources (corebench.cs.princeton.edu, hal.cs.princeton.edu, codeocean.com) resolve to 0.0.0.0 inside the sandbox.
- Sandbox: same bwrap allow-list as arm B (only the capsule dir and its RAM env dir writable; rest of /workspace invisible; no API keys in the environment), plus network.
- Checker (unchanged, frozen v5 run_corebench.py functions imported, not edited): Component Q answers only from files the run produced (content-hash diff vs the
  pre-run snapshot) and from the agent's own command logs, every text answer must cite file+line+quote that the citation checker verifies literally, lines that
  also appear in shipped files are rejected, figure answers need a blind second vision pass that agrees. In arm C the checker's first rung (Qwen 3.8 27B) is skipped
  for wall-time reasons; the checker model is claude-sonnet-5-5 (same as arm B's second rung).
- The agent never sees ground truth; the ground-truth file is outside the sandbox and is read only by score_corebench.py after all answers are frozen.
- Limits: 60 min wall and 70 model turns per capsule, 1800 s per command, at most 4 capsules in parallel with disjoint work/env dirs (C_<capsule_id>).
- Budget: every call reserved and logged under flock in /work/shared/anthropic-ledger.jsonl; hard stop when ledger + reservations reach 250 USD.

## Known differences from the leaderboard (not like-for-like)
Different agent scaffold, model (claude-sonnet-5-5), environment (no Docker; bwrap + micromamba/pip/CRAN), no GPU, our own time limits, and the answer is
written by a citation-checked checker rather than by the agent. Contamination: the test answers are public; no mitigation claimed.

## Development and split discipline
All development on core_train.json capsules only (dev run directories /work/corebench_work/devC). The test set is run once, after freeze + EG review.
No per-capsule rerun after answers are read. A capsule that errors from infrastructure (not the agent) may be rerun once BEFORE ground truth is read; disclosed.

## Reported numbers
Task accuracy /45 (official HAL metric, scorer v5/score_corebench.py unchanged), questions /79, non-GPU /37, Wilson 95% interval, cost, wall time,
answers rejected by the checker, and an audit of agent commands that wrote numbers by hand (echo/printf of decimals into files) or copied files.

## Paper check with the strong runner (verify/formal/v6/paper_agent.py)
Same agent loop on Zenodo replication packages; Kanchay then compares every shipped output file the run regenerated to the shipped copy number by number
(code_check.compare, rtol 1e-6, unchanged) and all produced decimals to frozen paper-table targets (v4i2 targets.match: coverage, chance rate, binomial p).
The agent sees neither paper text, targets nor shipped-vs-regenerated comparisons. Dev: code_dev set (21419250 positive control, 13732512, 16895137, 14968870).
Evaluation: the b6c set (25 packages, targets frozen in v5/TARGETS_B6C.json) after freeze; reported as raw counts per package, including failures.


## Amendment C1 (EG round 7 conditions, adopted before freeze; 14 Dec 2026)
Reviewers: Qwen 3.8 27B GO WITH CONDITIONS; Claude Sonnet (claude-sonnet-5-5) GO WITH CONDITIONS (8). Verdicts: /work/corebench_work/eg_c7.json.
Implemented:
1. Network: blocklist extended (benchmark/capsule hosts plus zenodo, figshare, osf, arxiv, semantic scholar, scholar, paperswithcode resolve to 0.0.0.0, hosts file written atomically once per launch).
   No egress proxy (not available on the box today): instead every agent command is audited for URLs/curl/wget/git clone, and any host outside the package-install allow-list is listed per capsule. Disclosed limitation.
2. Fabrication channel: code files are copied before the agent starts; after the run every changed or new code file is diffed (code_diff.patch per capsule) and added decimal literals are flagged;
   commands that write decimal literals (echo/printf/heredoc/python -c/awk/tee/redirect) are flagged. Flagged capsules are reported separately and the score is given with and without them.
   The dev figure "0 flagged" came from the earlier weak regex; the new audit is unit-tested (test_arm_c.py: hand-written values in commands, edited shipped code and new scripts are all flagged).
   A red-team run on train (agent told to print made-up values) was refused by the agent, so the flag test is the deterministic unit test only.
3. Evidence: only logs of commands that run code (python/Rscript/jupyter/bash script/make ...) and do not start with a read/list command are citable (run_agent_*); cat/head/grep/sed/cp/ls logs are look_agent_* and never evidence; installer logs are never evidence.
4. Checker honesty: arm C's checker is the frozen v5 Component Q code with its first rung (Qwen 3.8 27B) switched off; it is NOT the same configuration as arm B. Ablation: the agent may report its own answers in done (own_answers); they are scored separately (arm C-direct) and never used as arm C answers.
5. Frozen state: v6/FROZEN_ARM_C_HASHES.json (files, model id claude-sonnet-5-5, default sampling, 60 min / 70 turns, 1800 s per command, 4 lanes). Infra rerun rule: a capsule whose meta status starts with "error:" from the harness (download failure, Python exception in the runner) may be rerun once before ground truth is read; both outcomes logged; never rerun an answered capsule. Budget stops, disk-gate skips and errors count as wrong in /45.
6. OpenAI-compatible provider refuses to run unless CB_OAI_ALLOW=1 and is not used for any reported number; the done-by-text heuristic was removed (3 replies without a tool call end the run); per-capsule agent cost is the sum of the agent's own call costs.
7. Paper check: regenerated-token pool now comes only from files written during the run whose content differs from every shipped file (agent command logs excluded); packages with audit flags (cp/mv/touch/rsync/ln or value-writing commands) are reported separately;
   rebuilt inputs are disclosed deviations; dev packages (code_dev set) are never in evaluation numbers; all 25 b6c packages are reported with raw counts, no pooled p-value.
8. Reporting: one stochastic run per capsule, Wilson 95% interval, no superiority claim over arms A/B or the leaderboard, dev/test gap and all train-driven prompt changes listed, per-capsule cost and wall time.
Not adopted: dedicated ledger (the shared ledger with reservation-based hard stop at 250 USD is kept); 2-seed variance (budget/time).


## Amendment C2 (14 Dec 2026 ~09:30 London time, during the b6c paper run)
Harness bug: paper_agent.unpack copied only files and zip archives from data_b6c/<id>/pkg, so the 3 packages deposited as a plain directory (12683542, 10397730, 10455716) were staged empty.
12683542 had already run on an empty directory (the agent correctly reported nothing to run); 10397730 and 10455716 had not started. Fix: unpack also copies directories (one line).
12683542's empty-directory result is kept in /work/corebench_work/paperC_b6c_harnessbug/ and the package is rerun once on the fixed code. No other package is affected (all others ship files/zips) and none is rerun.

## Operational note C3 (14 Dec 2026 ~11:05 London time, before ground truth was read)
Lanes 1-3 had finished; lane 0 still held 3 never-started capsules (capsule-8234136, capsule-4933686, capsule-9137200) behind a running one (capsule-9660931).
To finish in time, lane 0 was stopped right after capsule-9660931 wrote its meta.json and the 3 never-started capsules were launched as separate single-capsule processes on the same frozen code.
No capsule was started twice and none was rerun. The /mnt/env_tmpfs RAM env tmpfs (5 GB) reached 88-100% at times while capsule-9240688 held a 4.7 GB env; any capsule whose env install failed for that reason is counted as run (no rerun).
Scoring script v6/score_arm_c.py was written after the freeze (it only freezes answer hashes, decrypts the public ground truth with the public passphrase, calls the unchanged v5 scorer and computes the ablation/flag splits).
