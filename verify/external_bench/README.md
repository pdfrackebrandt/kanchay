# External real-package ground-truth set (private, pre-registered)

This is the first freeze of a real-package validation set for Rivendell.
It is **not** a public release of the tool, and it is **not** a scored
result. The universe and the first cited labels are committed before any
Rivendell run on these packages.

## What is frozen

- `manifest_v1.json` (SHA-256 in `manifest_v1.sha256`): 177 pre-registered
  cases from two public corpora.
  - 110 studies from Brodeur et al. (2026), *Nature*, supplementary
    list of articles and reproduction reports.
  - 67 I4R reports (64 articles, a few with two teams) from Brodeur,
    Baki, and Fazio (2026), I4R DP 326, Appendix B (*Psychological
    Science*).
- `labels_v1.json` (SHA-256 in `labels_v1.sha256`): only cases with an
  explicit, citable statement in a public source. This first freeze has
  12 `error_present`, 6 `clean_reproduced`, and 1 `transcription_only`.
  That is short of the ≥30 + ≥30 target. Further labels will be added
  from the already-listed reports, still before scoring the case.

No ground truth is invented. A case without a quote stays unlabeled and
is not scored.

## Rules

- Public, read-only downloads only. No sign-ups or accounts. If a
  deposit (for example some openICPSR projects) presents a login wall,
  the fetch records `login_required` and skips it.
- Do not commit data whose licence forbids redistribution. The fetch
  script writes files to a box-local cache and records URL, licence, and
  SHA-256 in git. Restricted payloads stay off the repo.
- Free tools and models only. The official code check on these packages
  does not call an LLM. If a later add-on does, it uses Pantera through
  the shared limiter, at most 4 concurrent, with anonymous prompts.
- Resumable box jobs with `flock`, registered in `resume.d`.

## Scoring protocol (pre-registered, not yet run)

A package is **flagged** if the official code check withholds the top
tier for a reason other than an information-only note (number mismatch
versus the paper, a run failure after a recognised entry point, a
metamorphic violation, a known-truth failure, an outcome-filter or
lookahead flag, or an error-level hygiene finding).

- **Detection rate:** flagged / n among labeled `error_present` packages
  that are runnable, with a 95% Wilson interval.
- **False-alarm rate:** flagged / n among labeled `clean_reproduced`
  packages that are runnable, with a 95% Wilson interval.
- **Not-runnable** (Stata/MATLAB-only, no recognised entry point, missing
  data, login wall) is reported separately and is not a detection or a
  false alarm.
- `transcription_only` is excluded from the primary error-present recall.
- Many documented coding errors still computationally reproduce: the
  shipped script matches the published tables. A number-differ against
  the paper is expected to pass on those cases. Any detection has to
  come from metamorphic, known-truth, or similar checks. That is the
  hard, and decisive, part of this set.

Do not score an unlabeled case. Do not add a label after looking at
Rivendell's output for that case.

## How to run (box only)

    python3 verify/external_bench/fetch_external.py
    python3 verify/external_bench/bench_external.py

The default cache is `/work/ecc-jobs/rivendell_external/packages`.
The resumable job wrapper is `/work/ecc-jobs/rivendell_external/run.sh`.
