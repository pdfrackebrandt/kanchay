> Older overview from before the rename (Yachaywasi, now Kanchay). The current overview is the root [README.md](../README.md).

# Yachaywasi: verify papers, don't just predict them

This repository is the home of `verify/`, `platform/` and `web/`. The research programme (screener, grading, retro, and the automated journal) lives in `ecc/`.

The research tree locates this home as the parent of `ecc/`, or with `VERIFY_HOME`, or as a sibling checkout, plus a commit pin (`docs/VERIFY_HOME.md`). From this tree, `pip install -e .` installs the `rivendell_verify` facade; it does not copy `verify/`.

Two parts:

- **`verify/`**: a one-command checker for a research paper. `verify/run.sh paper.pdf [code_dir_or_zip]` writes
  `report.md` and `report.json` with three sections:
  - **(A) Math.** Extracts the theorems and propositions. Checks symbolic claims with sympy and attempts Lean 4 +
    Mathlib proofs of up to 2 core statements. Each is marked verified / not-falsified / failed / not-formalisable.
  - **(B) Code.** Reruns the replication package (R or Python) in a working copy and compares every regenerated
    number with the outputs the authors shipped (rtol 1e-6). Also looks the numbers up in the PDF text. Verdict:
    reproduced / partial / failed / not-runnable. Stata and MATLAB packages are flagged as not-runnable.
  - **(C) AI opinion (uncalibrated).** Several free, open models read a blinded copy (no author names, affiliations
    or URLs). Each gives 1-5 scores and probabilities for checkable questions. These are labelled opinions, not
    calibrated forecasts; accuracy is claimed only for code rerun and maths checks. Every call goes into an
    append-only ledger (`verify/ledger.jsonl`) so it can be Brier-scored later against outcomes.
- **`platform/`**: a local prototype of a review platform built around those checks (spec in `docs/PLATFORM_SPEC.md`).
  It covers earn-only credits, the submission fee or an institution waiver, hashed identity, a hash-chained
  prediction ledger, Brier-weighted referees and collusion/bot checks.

## Run it

```
bash verify/setup.sh   # Python venv, R from conda-forge (needs micromamba), Lean 4 + Mathlib cache; prints env exports
verify/run.sh paper.pdf path/to/replication_package.zip out/
python3 -m unittest discover -s platform/tests -v
```

Models: `VERIFY_LLM` and `VERIFY_REFEREES` take `ollama:<model>` or `openrouter:<model>:free` only.
`verify/run.sh` executes the package's own code, so run it in a disposable machine or container.

## Demo result: *Measuring Markets for Network Goods*

The replication package is on Zenodo (10.5281/zenodo.21419250, R), and the PDF is public. The full report is in
`verify/demo/measuring_markets/report.md`.

- **Code: reproduced.** All four modules ran in 90 s. 492 regenerated numbers across appendix tables A1-A8, the
  sample table and three scalar files match the shipped outputs, with 0 mismatches. Most decimals also appear in
  the PDF text (e.g. 28/28 in table A2, 36/36 in A8).
- **Math: not-formalisable.** One statement (Proposition 1) was found. The small local model could not state it in
  sympy or Lean, so nothing was proved either way.
- **AI opinion.** Two local models gave a mean P(headline reproduces) of 0.8. Uncalibrated opinion only — not a
  product accuracy claim. The top-journal question was already settled when it was asked (the paper is published),
  so it is not a fair scoring case either.

## Prototype disclaimer

`platform/` is a **local prototype** on `127.0.0.1`. It is not a live service. **Payments and identity
verification are stubs** (invite-only placeholders; no Stripe): no money moves, and no ORCID, email or payment
provider is connected. **Public claim:** AI scores are opinion, not calibrated forecasts; accuracy is claimed only
for code rerun and maths checks. An authenticity signal is a prompt for human follow-up, never a finding of
misconduct, and a `failed` reproduction means "we could not reproduce it in this environment".

Owner product decisions (locked 5 Nov 2026): `docs/OWNER_DECISIONS.md`.
