# Phase D: Kanchay on the public CORE-Bench Hard test set (13 Dec 2026, DRAFT for EG review; nothing run yet)

Status: protocol only. Base: PLAN_V5.md rule 8 ("no headline comparison to CORE-Bench until Phase D measures a like-for-like number").
Written before any capsule is downloaded, before any Phase D code is built, and while b6c is still running. Grading/repair model: Qwen 3.8 27B.

## 1. Facts about the benchmark (checked 13 Dec 2026 from the public sources, not from memory)
- Public test set = 45 tasks / 45 capsules (HAL page: "45 Papers in Public Test Set"); 79 questions (46 contain "fig" = figure questions, 33 text/number).
  22 Python, 23 R; 8 tasks flagged GPU; fields: 18 computer science, 14 social science, 13 medical.
- Task list and questions: hal-harness hal/benchmarks/corebench/core_test.json.gpg (sha256 49f61237...3c14; passphrase is public and given in the repo README).
  Decrypted json holds, per task: capsule_id, task_prompt, language, gpu flag and "results" = 3 ground-truth runs. The Hard question strings are the KEYS of results[0],
  i.e. questions and answers live in the same field, so blinding must be done by code (section 3), not by trust.
- Capsules: https://corebench.cs.princeton.edu/capsules/<capsule_id>.tar.gz (public, HEAD works). Compressed total 7.6 GB; median 14 MB; 30 tasks <= 50 MB,
  39 <= 200 MB, 42 <= 500 MB; the four largest: capsule-9137200 2.6 GB, capsule-9670283 1.7 GB, capsule-5507257 0.73 GB (GPU), capsule-1900704 0.43 GB.
  Sizes in /work/corebench_work/capsule_sizes.json.
- Hard level (official HAL CoreBenchHard): agent gets the capsule MINUS results/, REPRODUCING.md, environment/, code/run.sh, code/run, train* data files,
  cache dirs, checkpoints, __pycache__; prompt = "Task: codeocean_hard ... you need to <task_prompt> to answer the following questions: <question keys> ... install all of the requirements found in the Readme file and then run the commands".
  Agent writes report.json {question: answer}. make_blind_tasks.py builds exactly this prompt from keys only.
- Official metric (HAL evaluate_output / get_metrics, ported verbatim in v5/score_corebench.py): a TASK counts only if ALL its questions are right.
  numeric: inside the 95% prediction interval of the 3 ground-truth runs (t(0.975, 2) = 4.3027); list: exact equality; string: case-insensitive equality;
  "%" stripped, numeric strings parsed; keys not in the question set are ignored; missing keys are wrong. Accuracy = correct tasks / 45.
- Published SOTA on this exact set (HAL leaderboard, retrieved 13 Dec 2026): Claude Code + Claude Opus 4.5 77.78% auto-graded (95.5% after the HAL team's manual fixes of grading errors);
  Claude Code + Sonnet 4.5 62.22%; CORE-Agent + Opus 4.1 51.11%; an open-weight row on the page: DeepSeek V3.1 with CORE-Agent 20.00%. HAL has declared the benchmark solved. Their time and cost caps are not stated on the page, so ours are our own and disclosed.
- The original authors' harness (siegelz/core-bench) is unmaintained; the maintained one is princeton-pli/hal-harness. We use HAL's scoring logic, not its agent scaffolds.

## 2. Split discipline (no tuning on the test set)
- core_train.json (45 tasks, 102 questions, none GPU, public plain json on the dataset page, sha256 3df47f1b...0730) is the DEV set. All Kanchay-for-CORE-Bench development,
  prompt writing, answer-extraction tuning and the smoke test use train capsules only. The test set is run once, after the freeze in section 7.
- Test-set facts used before the run are limited to what section 1 lists (counts, sizes, languages, GPU flags). Nobody reads test questions' content to design rules.
- Contamination disclosure: the test answers are public, so a model trained on the web may have seen them. Reported as a limitation; no mitigation claimed.

## 3. Blinding and anti-leakage (enforced by files and processes, not by promises)
1. blind_test.json (made by make_blind_tasks.py) holds only capsule_id, language, gpu, task_prompt, question keys and the prompt text. The ground-truth file
   (core_test.json) is chmod 600 in /work/corebench_work/, outside every repo, outside every agent work dir, and is opened only by score_corebench.py.
2. Capsules are extracted by streaming through a filter that drops every path the official Hard filter drops (any path component "results", REPRODUCING.md, environment/,
   code/run.sh, code/run, train* tabular files, cache/Cache, checkpoint/.ckpt, __pycache__). Dropped members are never written to disk, so the runner cannot see them. After extraction the runner asserts none exist.
3. The model sees only: prompt text, files inside the filtered capsule, outputs of code it ran, and installer logs. Never ground truth, never other tasks' answers, never the leaderboard traces.
4. Network: only package installation (PyPI, CRAN, apt mirrors) through Kanchay's existing install sandbox, every installer command logged (as v5 requires). No general web access, no web search,
   no fetching of the paper's published values. This is stricter than the leaderboard agents and is disclosed.
5. Answer extraction is "read, never guess": a value may be reported only if it appears in an output the run produced (stdout, produced file, produced figure). If the code did not run, or the
   value is absent, the question is left unanswered (counts wrong). No prior-knowledge answers, no random fill. The log keeps the evidence line for every answered question (audited by a script, not the model).
6. Scoring happens once, after all 45 report.json files are copied to answers_frozen/ and hashed. No rerun after scoring; no per-task retry except the in-run repair rounds of section 4.

## 4. How Kanchay maps to a CORE-Bench Hard task (pass@1, one attempt per task)
Arms, reported side by side as in b6c: (A) deterministic arm = Kanchay v5 runner only (README-stated install of dependencies via the allowed installers, run the scripts named in task_prompt, capture outputs);
(B) repair arm = A plus the frozen v5.2 repair agent (Qwen 3.8 27B; environment and run order only, never outputs). Both arms then use one new component:
- Component Q (answer extraction, new; built and tuned on train only): Qwen 3.8 27B reads the files and stdout the run produced and fills the question keys; numeric answers copied with full printed precision; each answer must cite
  the file and line it came from; a checker script rejects any answer whose cited string is not literally in the cited output.
- Figure questions (46 of 79 questions; 34 of 45 tasks have at least one): require reading an image. First step on train: probe whether Qwen 3.8 27B reads images
  through Pantera. If not, a free vision model (OpenRouter/OpenCode free tier) is allowed for figure questions only and every report states it ("figure questions read by <model>"). If neither works, figure questions
  are unanswered and the score is a lower bound; the report says so.
- Limits fixed before the run: 4 repair rounds, 45 min wall per task, max 4 Pantera calls in flight (shared with any b6c job, see section 6), no paid API.
- GPU tasks (8): the box has no GPU; they are run on CPU with the same limits and counted, and the report gives both the 45-task headline and the 37-task non-GPU number.
- Reported numbers: both arms, 45-task accuracy (headline; GPU tasks count wrong if they fail), non-GPU accuracy, per-language, per-field, tasks that did not run, and failure causes. Wilson 95% interval. No other metric is substituted.

## 5. Environment reality on the box (13 Dec 2026)
No Docker, no conda, no R on the box today; bwrap and apt are present (b6c uses apt). The official harness runs each task in a Docker image with Python/R preinstalled; we use apt/pip/CRAN inside Kanchay's sandbox instead.
This is a different environment from HAL's and is disclosed as such. 23 R tasks need r-base (about 1 GB with common libraries); installing it is blocked until disk allows (section 6).

## 6. Disk and RAM streaming plan
- Hard gates, checked before every download and every 60 s during a task: free space on / >= 6 GB (the b6c rule) AND >= 3 x compressed capsule size + 2 GB; MemAvailable >= 4000 MB. Otherwise the worker waits; it never deletes files it did not create.
- Download as a stream: curl -sSL URL | tar -xz with the exclude list of section 3. Compressed archives are never stored. One capsule at a time per lane; at most 2 lanes while b6c runs, up to 4 afterwards.
- Work dir /work/corebench_work/run/<capsule_id>/ (not in a repo). After the task: copy report.json, evidence log and the installer log (all small) to /work/corebench_work/answers/<capsule_id>/, then delete the work dir and any pip/R/apt caches the task created.
- Order, fixed now: ascending compressed size. The four capsules > 400 MB run last and only when free space >= 12 GB (capsule-9137200: >= 16 GB). If the gate is never met they are reported as "not run (disk)" and count wrong in the headline.
- Pantera: Phase D uses no Pantera slot while b6c is active, except the single-slot train-set smoke test; after b6c finishes, up to 4 in flight (2 for answer extraction, 2 for repair).
- Today (13 Dec): free space on / has been 0.7 to 7.7 GB and b6c needs >= 6 GB, so NO capsule is downloaded now. Only three small train-set capsules are allowed for the smoke test, after free space >= 8 GB.

## 7. Freeze and execution order
1. Build Component Q and the capsule streamer on train only; run the 3-capsule smoke test (train, smallest non-R first), then up to 12 train capsules; fix bugs, not rules, after seeing test-free dev results.
2. Freeze: sha256 of runner, extractor, checker, blind_test.json, score_corebench.py, prompts, limits and capsule order into v5/FROZEN_COREBENCH_HASHES.json; commit; record in EG_LOG.md.
3. Run all 45 test tasks once per arm (A then B). 4. Freeze answers, score, publish all 45 rows including failures.
5. Any post-freeze change is a new amendment with a new EG review and the result is labelled as post-freeze.

## 8. Claims allowed after the run
- Allowed: "Kanchay with Qwen 3.8 27B (an open model, no paid API) scores X/45 = Y% under the official HAL auto-grader on the CORE-Bench Hard public test set, pass@1, with a stricter network rule and a different (non-Docker) environment", next to the published 77.78% (and 95.5% manual) for Claude Code + Opus 4.5, not as a like-for-like model comparison.
- Not allowed: "beats SOTA" unless X > 77.78% on the auto-graded metric; quoting 95.5% as comparable (it includes manual regrading we did not do); reporting only non-GPU or only successful tasks as the headline.

## 9. Open risks (stated, not solved)
Figure questions without a working vision model; R environment cost on a nearly full disk; Qwen 3.8 27B answer extraction on long logs; CPU-only GPU tasks; CORE-Bench answers being public.

## 10. EG round 1 conditions (both reviewers GO WITH CONDITIONS), adopted before any Phase D code or download
1. Citation checker (section 4) must check that the answered value sits inside the cited file AND within the cited line; validated on train with deliberately wrong citations (must reject) before freeze. (free reviewer 5)
2. Time, cost, attempts and environment differ from the published rows; every comparison line says "not equivalent: different model, scaffold, environment, caps"; "beats SOTA" is never written unless X > 77.78% AND the caps/environment difference is stated beside it. (free 1)
3. Disk-blocked capsules are reported in a separate column ("not run: disk"), counted wrong in the headline accuracy, and also shown as a no-penalty bound (X/(45 minus not-run)). Pre-registered here. (free 2)
4. Vision availability on train is verified before freeze; if absent, the headline says figure questions are unanswered and the score is a lower bound. (free 3, qwen)
5. Phase D never deletes or caches into any path b6c uses and never writes under /work/rivendell outside plan/code/log files; it checks b6c's own free-space gate (>= 6 GB) before every download. (free 4)
6. "No paid API" holds; the free vision model, if used, is a free-tier model only and named in the report. The public-answer contamination limitation is stated in the report with no mitigation claimed. (free 6, qwen)
7. R-base install is started only when the section 6 gate allows; no waiting rule is changed. (qwen 1-2)

8. (round 2, free reviewer) Ground truth stays encrypted at rest: core_test.json.gpg is kept; the decrypted copy was deleted after blind_test.json and the size table were made; it is decrypted to a temp file only inside the scoring step (after answers_frozen/ is hashed) and deleted right after. The plain train json is dev data and may stay. The scorer takes the decrypted temp path as GT.json.


## 11. Amendment A1 (13 Dec 2026, before any test capsule is downloaded; owner instruction of 13 Dec: no free models, Claude API credits allowed under the $270 cap)
Supersedes the "no paid API" and "free vision model" parts of sections 4, 8 and EG condition 6. Everything else stands.
1. Models: repair ladder per task = Qwen 3.8 27B, Qwen 3.8 27B, Claude Sonnet (claude-sonnet-5-5), Claude Opus (claude-opus-5-5): 4 rounds max, one model per round, escalate only when the previous round left a failing or missing run. No free models anywhere.
2. Component Q: Qwen 3.8 27B extracts text answers first; questions it leaves unanswered or whose citation the checker rejects go once to Claude Sonnet. Same checker for both.
   Figure questions: Claude Sonnet vision reads ONLY images the run produced (new/modified files, figures embedded in produced HTML, pages of produced PDFs); the answer must name one of those images. Shipped files that the run did not create are never evidence.
3. Citation checker (EG condition 1): cited file must be a run output, the cited line must exist, the quote must be literally in that line and the value must be in the quote (numbers: equal at the printed precision, also x100 / /100 for percent). Unit test with 5 deliberately wrong citations (wrong line, non-output file, wrong value, out of range, wrong string) must reject all: run_corebench.py selftest.
4. Budget: every Anthropic call is appended to /work/shared/anthropic-ledger.jsonl under flock (ts, model, tokens, cost at conservative list prices, task, purpose). The runner refuses any call that could take the ledger total to >= 250 USD (cap 270) and stops the run; tasks after the stop are reported "not run: budget".
5. Claims (section 8) change to: "Kanchay (Qwen 3.8 27B with Claude Sonnet/Opus escalation and Claude vision for figures)". The open-model-only number is the arm-B rows answered without any Claude call, reported separately. Cost per task (USD) is reported.
6. Sandbox: each script runs under bwrap with no network, read-only system, only the capsule dir writable, no credentials in the environment. Installs (pip into a per-task venv, CRAN into a per-task library, no caches) happen between runs. R 4.4.3 from /work/repro/renv (with pandoc) replaces apt r-base, so section 5's R blocker is gone.
7. Smoke-test gate: the 3 train smoke capsules (< 1 MB each, work dir deleted after each) run at >= 7 GB free instead of 8 GB while b6c is active; b6c's own 6 GB gate is still checked before every capsule. Test-set gates of section 6 are unchanged.


## 12. Amendment A2 (13 Dec 2026, after the train smoke, before any test capsule download): answers EG round 3 (Claude Sonnet, 11 conditions)
1. Per-capsule environments (cond. 9): a static micromamba binary (/work/corebench_work/bin/micromamba) builds, inside the capsule work dir only, either a clean Python of a requested version (interpreter from conda-forge, libraries from PyPI wheels) or an R 4.4 env with conda-forge binary R packages (r-*). Repair kinds: pip, r, conda, python. A failed CRAN install falls back automatically to the conda-forge binary r-<name>. Env build only at >= 6.5 GB free, one build at a time across lanes (flock), package cache deleted right after the build, env deleted at once if free space falls below 6 GB; work dir + env + caches deleted after every capsule.
2. Sandbox (cond. 3): bwrap allow-list (/usr and its /bin,/lib,/lib64,/sbin links; a fixed list of /etc entries; read-only base Python and R prefixes and the micromamba binary; the capsule dir is the only writable path; unshare all namespaces; no network while running; installs use the same sandbox with network). Nothing else of /workspace exists inside. Environment is rebuilt from an allow-list (no credentials). Unit test in run_corebench.py selftest: ground-truth files, the encrypted test file, blind files, answers, ledger, scorer and model env file are invisible; no network; no KEY/TOKEN variables.
3. Evidence (cond. 2): "produced" = SHA-256 content differs from the extracted capsule AND equals no shipped file's hash. Stored outputs are stripped from shipped .ipynb before the snapshot. Remaining limitation (stated, not mitigated): a script that prints shipped data verbatim produces citable log lines.
4. Budget (cond. 4): reserve (estimated max cost) -> call -> reconcile, the check and the reservation under one flock on the shared ledger lock; reservations expire after 30 min; network/5xx failures ledgered at estimated input cost; 4xx not billed. Stop at 250 USD total ledger (cap 270). Worst-case projection: 45 tasks x (repair Sonnet + Opus ~0.12 USD + answer ~0.06 + figure read + verify ~0.10) ~ 13 USD per arm; well under the stop.
5. Figures (cond. 1): the cited image must be a run output not identical to a shipped file, the answer must quote the axis/legend/title text that locates it, and an independent second Claude Sonnet vision call that sees only that image must confirm "supported". Train-only negative test (CB_NEG_TEST=1): each figure answer is re-checked against a wrong image (another produced image, else a generated blank image) and must be rejected.
6. Arms (cond. 5): arm B (Qwen 3.8 27B with Claude escalation and Claude vision) is the headline and runs first; arm A runs afterwards with Claude fully disabled (open model only, deterministic install/run + Qwen 3.8 27B answer extraction; figure questions unanswered). "Open-model-only" row = arm-B tasks with zero Claude calls (meta.json), denominator stated.
7. Routing (cond. 7): figure questions are those whose key contains "fig", exactly as the HAL scorer counts them (score_corebench.py is the verbatim port), so routing and scoring agree. Large images are downscaled (PIL) instead of dropped.
8. Wall time (cond. 10): 45 min per task covers installs, repair and runs; model calls after the wall still finish. Per-task meta.json gives Claude calls, approximate USD and status (error/disk/budget separated from wrong answers); figures used are copied to the answers dir.
9. Claims (cond. 11): Claude models may have memorized public answers (contamination at least as large as for the HAL rows); every comparison line says "not equivalent: different model, scaffold, environment, caps"; all 45 rows are published with cost per task.
10. Not adopted: cond. 6's removal of the x100 rule (kept: HAL itself strips "%" and the checker still needs the literal number in the cited line); cond. 8's per-task diff against the HAL loader (the filter is a line-by-line port of CoreBenchHard._get_capsule_files_dict; symlinks are dropped and counted in meta.json "dropped").


## 13. Amendment A3 (13 Dec 2026, before the test run): EG round 4 (Claude Sonnet GO WITH CONDITIONS, Qwen 3.8 27B GO)
Adopted: checker uses x100/÷100 only when the quote or question has a percent; strings must match a whole token; any cited line equal to a line of an unchanged shipped text file is rejected (echo of shipped content); the second figure pass is BLIND (sees the question and the single cited image, not the claimed value) and must agree (numbers within 5 %, strings/lists exactly); 408/429 failures are ledgered at estimated cost; selftest extended (x100 without %, substring string) and passes 10/10 with the sandbox test.
Envs live on a dedicated 4 GB exec tmpfs (/mnt/env_tmpfs, RAM; build only at MemAvailable >= 5000 MB, removed if < 4000 MB); inside a conda R env the conda-forge binary is tried before CRAN.
Disclosed, not fixed before this run (reported as limitations): install-time network is not host-allow-listed (installers run in the same allow-list filesystem sandbox, logs kept); no offline diff against the HAL loader beyond the line-by-line port; figures embedded in some rendered Rmd HTML are not extracted (train 9168639, 1324693 ran but gave 0 answers); arm A has no repair rounds (deterministic + Qwen 3.8 27B extraction, Claude off) and is the open-model-only number; package drift on PyPI/CRAN/conda-forge makes reruns non-identical (install logs kept per task).


## 14. Amendment A4 (13 Dec 2026, launch freeze; bug fixes found on train only)
1. Every meta.json records runner_sha256 (sha256 of run_corebench.py); freeze_check_corebench.py refuses to launch on any hash mismatch.
2. Bug fixes from the 12-capsule train validation: Opus calls no longer send the thinking parameter (Opus rejected it with HTTP 400, so the Opus repair rung never ran in earlier train runs); conda-style pins in "python" envs map to pip "==X.Y.*" (the 3497606 non-convergence: "scikit-image=0.16" became "==0.16", which PyPI cannot match); notebooks run via "python -m nbconvert"; HTTP error bodies are kept in the call log.
3. Disk: the >= 6 GB gate is checked before every capsule and before every env build; envs AND the per-capsule pip venv live in RAM (/mnt/env_tmpfs, 4 GB tmpfs; MemAvailable ~9.6 GB at freeze); the venv used to sit on disk and large pip installs (e.g. tensorflow) took free space to 4.97 GB on train, which this fixes. Free space can still dip inside a task because other jobs share the disk (one train capsule ended at 4.98 GB); a 60-s in-task watchdog is not implemented and this is disclosed.
4. Train validation uses 12 train capsules (8 Python, 4 R, 6 with figure questions) at the final code; result reported in EG_LOG.md. No rule changes.


## 15. Amendment A5 (13 Dec 2026, launch freeze): EG round 6 (Qwen 3.8 27B GO; Claude Sonnet GO WITH CONDITIONS, 10 conditions, all reporting or disclosure)
Adopted for the report: (1) arm A (Claude off) is the only "open-model" number; the arm-B zero-Claude subset is shown only as an outcome-selected subset with its denominator. (2) Install-time network is OPEN (not host-allow-listed); installer logs are kept per task; sections 3.4 wording "only package installation" is withdrawn. (3) Echo hole: whole-line matches to shipped numeric lines are rejected; partial-quote echoes and non-numeric echoes are NOT caught; disclosed. (4) Frozen state = FROZEN_COREBENCH_HASHES.json, checked by freeze_check_corebench.py inside launch_corebench.sh; arms were reordered by A2 and code changed after A3 (A4), all before any test download. (5) A budget stop mid-task loses that task's answers (status "budget stop"); projected spend (~0.3-0.5 USD per task) is far below the 250 USD stop. (6) No diff against the HAL loader beyond the line-by-line port; disclosed. (7) Non-equivalence also covers: run commands are seeded from the task prompt (default_runs) and the repair model sees README + file list. (8) Per question, the report states the route (text citation vs vision + blind agreement); the train negative-image test result is reported. (9) No in-task disk watchdog (accepted; with venv and envs in RAM the disk stayed >= 6.2 GB on train). (10) Claims sections 4, 6, 8 are superseded by A1-A5: Claude is used; every comparison line says "not equivalent: different model, scaffold, environment, caps, contamination"; the 95.5% manual figure is never compared.


## 16. Amendment A6 (13 Dec 2026, written before any ground truth was read): infrastructure-error reruns, disclosed deviation
After the frozen launch, an operator added two extra arm-B lanes (explicit --ids lists, lane2.log, lane3.log) on top of the original --lane 0/2 and 1/2 processes. Lanes skip a capsule only if meta.json exists, so a capsule could run twice at once in the same work and RAM-env paths. Arm B ended 45/45 with 9 infrastructure errors (venv creation failed in 2-9 s for 3301293, 3418007, 4252248, 5136217, 6003668, 9240688, 9832712; FileNotFoundError on _kanchay for 0851068, 1900704). Arm A had 9 venv-creation failures of the same kind (0504157, 1724988, 2708693, 2804717, 3262218, 4299879, 7186268, 9240688, 9911222; each 3 s, sequential, 20:23 box time; only the two original arm-A lanes existed, so these are NOT lane collisions; the likely cause is the RAM tmpfs /mnt/env_tmpfs being unavailable or remounted at that time, not verified). 
Treatment: the 18 error capsule dirs were moved to test/_collided/<arm>/ (kept for audit), and only those capsules are rerun once on the frozen code (run_corebench.py sha256 789c8fa41eec9c03..., same flags: --min-free-gb 6 --sizes capsule_sizes.json), in up to 4 parallel processes with disjoint --ids lists. Selection criterion: status "error: ..." caused by venv creation or missing _kanchay dir; never an answer. Capsules that still end in an infrastructure error are left as-is and counted wrong. The frozen set_sha256 covers the plan file; this amendment changes PLAN_COREBENCH.md after launch (disclosed). Ground truth is decrypted only after all reruns exit.

A6 addendum (13 Dec 2026, still before ground truth): arm-A capsule-9670283 stalled for 39 min on a hung curl download (no bytes received for the last 30+ min; the same capsule downloaded in 273 s in arm B). I killed the curl process (an operator action, not based on any answer); the runner recorded "error: ReadError: unexpected end of data". Treated as an infrastructure error: dir moved to test/_collided/A/ and rerun once on frozen code. Note: claude_usd_approx in meta.json is a ledger-delta and is wrong under parallel lanes; arm A runs with Claude disabled (claude_calls = 0 in meta.json).
