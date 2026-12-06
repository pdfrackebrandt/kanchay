# verify/: one-command paper check

```
bash verify/setup.sh            # once: Python venv, R (conda-forge), Lean 4 + Mathlib cache; prints env exports
export VERIFY_PYTHON=... VERIFY_R_PREFIX=... VERIFY_LEAN_PROJECT=...
verify/run.sh paper.pdf [code_dir_or_zip] [out_dir]
```

Output: `out_dir/report.md` and `out_dir/report.json` (default `verify_out/<pdf name>/`).

- **(A) Math**: extracts Theorem/Lemma/Proposition/... statements; a free model turns each into sympy (checked by
  `simplify` or 500 random points) and tries Lean 4 + Mathlib for up to 2 (3 attempts, `sorry`/`axiom` rejected).
  Status: verified / not-falsified / failed / not-formalisable.
- **(B) Code**: unpacks the package in a work copy, finds the entry point (`run_all.sh` incl. Gentzkow-template
  `get_inputs.sh`, master R/Python script, or notebooks), snapshots shipped outputs, reruns, diffs every number
  (rtol 1e-6) and checks decimals against the PDF text. Stata/MATLAB-only = not-runnable (flagged; no licences. Octave is the approved later path for MATLAB .m only).
  Verdict: reproduced / partial / failed / not-runnable.
- **(C) AI referee**: several free models, blinded, give 1-5 scores, key risks and probabilities; appended to
  `verify/ledger.jsonl`; score later with `verify/score.py ledger.jsonl outcomes.jsonl` (Brier; docs/REPRO_PLAN.md §8).

Env: `VERIFY_LLM` (math model), `VERIFY_REFEREES` (comma list), `ollama:<m>`, `selfhost` / `selfhost:<m>`, `openrouter:<m>:free`, or `zen:<m>-free`;
`VERIFY_OR_KEYFILE` for OpenRouter; selfhost reads `SELFHOST_BASE_URL` / `SELFHOST_API_KEY` / `SELFHOST_MODEL` (optional box-only env file, never committed); `VERIFY_TIMEOUT` (s, default 7200); `VERIFY_SKIP_MATH|REFEREE=1`.
The tool runs untrusted package code: use a throwaway box or container.
