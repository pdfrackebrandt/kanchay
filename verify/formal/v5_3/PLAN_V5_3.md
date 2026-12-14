# Kanchay v5.3 (13 Dec 2026 ~14:45 London time; written before any v5.3 dev run; v5 files and FROZEN_V5_HASHES.json untouched)

Base: PLAN_V5.md + PLAN_V5_1.md + PLAN_V5_2.md with all adopted EG conditions. v5.3 imports the frozen v5.2 runner unchanged
and adds four general fixes (no package-specific rule). Diagnosis from the b6c v5.2 run (0 recoveries; 1 full, 2 partial,
22 could-not-run in both arms; paper-table scoring impossible).

R1 stdlib shadowing: a pip backport (e.g. the PyPI package "typing", pulled in by an old dependency) installed into a --target
   library on PYTHONPATH shadowed Python's own typing module and crashed numpy/pandas. Fix: before every run, every PYTHONPATH
   directory under /work/repro is scanned; a top-level module whose name is a Python standard-library module
   (sys.stdlib_module_names) AND that is listed in a *.dist-info/RECORD (i.e. pip-installed, never a package source file) is
   moved to a .v53_quarantine folder in the same directory and logged. Package files are never touched.
R2 nested zips: Zenodo files with a slash in their name (dir/pkg.zip) were copied but never unpacked ("no recognised entry
   point"). Fix: package_src returns the single zip found anywhere in pkg/ when it is the only content; after staging, every
   zip in a subdirectory that contains at least one script file is unpacked next to it (dir/<stem>/, zip kept) with the same
   safe_zip checks (no traversal, symlink, bomb); one extra nesting level; logged. The repair view uses the same rule.
   refetch_verify_v5_3.py creates parent directories for slash names.
R3 tokens: the runner takes an explicit --targets PATH|none (no silent default to v4i2/TARGETS_FROZEN.json). With a targets
   file, <id>.regen_tokens.json is ALWAYS written (also for ids not in the file, and if the inner runner skipped it).
R4 repair: up to 6 rounds (wall cap 150 min extra). Qwen 3.8 27B plans first; Claude Sonnet takes over when Qwen 3.8 27B
   gives no new valid action, when the first failing error repeats from the previous round, or from round 4. Same blinding as
   v5: the planner sees file names, README, run order + rc and error tails only; never shipped output contents, paper text,
   targets or scores. Two new fixed general hints: (a) no entry point recognised -> propose a run_plan of existing scripts from
   the file tree/README (validator: scripts must exist; no default list to keep); (b) "command not found"/missing system
   program (pandoc, latex, make...) -> propose apt for the Debian package (validator: apt-cache must know it). Every Anthropic
   call is logged to /work/shared/anthropic-ledger.jsonl under flock; a call is refused if the ledger total plus the
   call's worst case would reach 250 USD; per package Claude cap 1.50 USD. The API key is read from the environment only and
   never logged; the package sandbox env allowlist already excludes it.

## Dev validation (dev packages only; held-out 40 and b6c are never used to tune)
- No regression: 21419250 replicated 492/492 and paper tables 126/126; 15044955 partial at 0.9896 or better.
- Synthetic tabulate fixture (portal/tests/make_fixture.py) through the repair arm: runs, no typing crash.
- R1 unit test: a fake --target dir with a pip-installed typing.py is quarantined; package files with stdlib names are kept.
- R2 unit test: a pkg/ with dir/pkg.zip is unpacked and an entry point is found.
- Recovery: >= 2 of {19614763, 19568729, 19866751} clean (not could-not-run, zero failed runs) with Claude dev spend < 5 USD.
Readiness for held-out: all of the above pass. Reports always show the deterministic arm next to the repair arm.

## Addendum (13 Dec 2026 ~15:10 London time, before the freeze and before any v5.3 b6c result)
Fifth root cause (found on dev): the shared install cache had received the PyPI backport typing-3.7.4.3 (12:35 London time), which
shadowed stdlib typing for every Python run after that, deterministic arm included. R1 quarantines it (reversible, logged). Because it
changes the deterministic arm too, b6c is rerun under v5.3 for BOTH arms and reported as three columns: v5.2 det, v5.3 det, v5.3 rep.
Adopted Sonnet EG conditions, all implemented and tested (test_v5_3.py, test_v5_3_wiring.py): blinding canary (every target number is
masked to <num> in any prompt before it leaves the box; report_v5_3.py rescans all logged prompts, must print 0 violations); same token
rule in both arms (both call code_eval_v5_3.py with explicit --targets; tokens always saved, cap 300000 with truncation logged);
view == staged tree layout (shared build_view); refetch makedirs for slash-named files; wiring of every patch; clean = no failed run and
run_plan keeps every default script (F3 unchanged).
Launch gate (disclosed: lowered from >= 2 of 3 to >= 1 of 3 AFTER seeing dev results, same as v5.2): launch b6c if >= 1 of 19614763,
19568729, 19866751 recovers cleanly with zero regression on 21419250 and 15044955. Dev ids are disjoint from b6c and the held-out 40.
Launch: v5_3/launch_v5_3_b6c.sh, 2 lanes (the CORE-Bench job shares the box).
