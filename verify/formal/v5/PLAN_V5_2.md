# Kanchay v5.2 addendum (13 Dec 2026 ~05:35 London time; before any v5.2 code change; b6c listed and targets frozen, never run)

Base: PLAN_V5.md + PLAN_V5_1.md (incl. A1, F1b) with all adopted EG conditions.
Observed on dev (DEV_VALIDATION.md, v5.1): 19866751's plan was accepted and the full pipeline runs (result pending);
19614763 blocked by the authors' own R package shipped in the deposit; 19568729: the model never proposed a full run order;
a failed install dropped from the overlay was proposed again in a later round.

## Three general fixes (all packages; no package-specific rule)
G1 install_local_r / install_local_py: install an R source package (directory with DESCRIPTION, or .tar.gz) or a Python package
   (directory with setup.py/pyproject.toml, or .whl/.tar.gz) that ships inside the deposit. "path" must be relative inside the
   package root (no "..", no absolute path) and exist in the package file list. Installed into the per-package overlay library;
   R build in the existing network install sandbox; logged with rc like every installer.
G2 tried set: every install action that failed (rc != 0 or package still not loadable) is kept in a per-package tried set across
   rounds; the validator rejects an identical action later (fed back as "already tried and failed").
G3 missing-input hint: when a failing tail contains "cannot open file", "No such file or directory" or "FileNotFoundError",
   the planner prompt adds one fixed, general sentence: check whether another script of this package writes that file and, if
   so, propose a run_plan that orders ALL default scripts so producers run first. No file names are added by the hint.

## Launch gate change (disclosed as decided AFTER seeing the v5.1 dev results)
Launch b6c if >= 1 of the 3 target dev packages (19866751, 19614763, 19568729) recovers cleanly in the repair arm (no failed
run; verdict not could-not-run) AND there is zero regression on 21419250 (492/492) and 15044955 (stays partial at the same
match share or better) with repairs on. Rationale: dev packages are smoke tests; the out-of-sample estimate comes only from b6c,
which always reports the deterministic arm beside the repair arm, so a weak repair arm cannot inflate the headline.
Reports state the gate was lowered after dev results.

## b6c
Unchanged: 25 packages (sets/code_heldout_b6c.json), targets frozen (v5/TARGETS_B6C.json, hashes in
v5/FROZEN_B6C_TARGETS_HASHES.json). Phase 1 deterministic arm for all 25, then phase 2 repair arm, 4 lanes each.
Scoring per PLAN_V5/V5_1 (negative sweep on the deterministic arm first; replicated vs paper-verified separate; Bonferroni).

## EG review (13 Dec ~05:45 London time), before any v5.2 code change
Qwen 3.8 27B: GO (lean_eval/eg/rv5_2_qwen.txt). Nemotron 3.5 Super (free): GO WITH CONDITIONS (rv5_2_free.txt). Adopted:
1. The gate (>= 1 of 3 clean recoveries, zero regression on 21419250 and 15044955) is registered in this file and committed before the v5.2 dev rerun starts; only outcomes produced after that commit count (including 19866751's in-flight v5.1 run, whose result had not been seen). No further gate change.
2. G2 compares canonicalized actions (keys sorted, "why" dropped, strings stripped, names lower-cased, paths normalized), so formatting differences cannot bypass the tried set.
3. run_plan keeps F3: it must list every default script; dropping scripts is rejected.
4. The gate rationale and the b6c analysis plan (PLAN_V5, V5_1, V5_2) are frozen and hashed before any b6c deterministic result exists.
