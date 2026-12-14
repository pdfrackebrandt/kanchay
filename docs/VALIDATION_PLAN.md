# Validation plan: what it would take to know Yachaywasi works

13 Nov 2026, Europe/London (GMT). Written while the repository stays private.
Nothing here is a decision to go public, deploy, stamp, post, or open a
sign-up. Those still need a logged owner yes, and only after the bars below
are met with real runs.

The current test suite is necessary plumbing and regression cover. It is not
enough, by itself, to support a public claim that the verifier works.

## 1. What "works" should mean

A user who hands Yachaywasi a paper and a replication package is entitled to
take the report literally. "Works" means those literals are true, with the
caveats printed next to them, and that we have measured how often they are
not.

The product makes three different kinds of claim. Only the first two are
accuracy claims (owner decision 5 Nov 2026, `docs/OWNER_DECISIONS.md`).

### Code check (accuracy is claimed)

The report says one of: reproduced, partial, failed, or not-runnable.

- **Reproduced** means: every regenerated number matches the authors' shipped
  outputs (relative tolerance 1e-6), every planned run succeeded, and the
  package actually rewrote those outputs (an idle script is not reproduced).
  It does **not** mean the identification is right, or that the code computes
  the scientifically correct estimand. The README and the demo already say
  this.
- **Reproduced+invariant** (the tier above reproduced) means the package also
  passed the metamorphic checks: results do not depend on row order or
  (when a regressor `x` is found) on the units of `x` in a way that is not a
  power of ten, and they do depend on the data. A withheld tier is worded
  "needs a human look", never as a finding of misconduct.
- **Partial / failed** means "we could not reproduce it in this environment",
  never misconduct.
- **Not-runnable** is reserved for a missing entry point, missing data, or
  proprietary software (Stata; MATLAB until an explicit Octave wiring). The
  label must not hide a package that did run.
- Supporting signals (decimals found in the paper, with a chance baseline;
  planted-shift recovery; run-log errors; N gaps; hygiene) must not be
  quieter or louder than their definitions: information-only signals must
  not change the verdict, and they must not be the only thing a user would
  need to notice a bad package if we later call the verdict trustworthy.

A code check that "works" is one that (a) agrees with itself when rerun,
(b) rejects a result-changing edit to a script whose shipped table was
left alone, (c) withholds a clean top tier, or reports a planted-shift
failure, on internally consistent but wrong packages, including fault
classes the checks were not written around, and (d) does not flag correct
packages, except for documented limitations.

### Maths check (accuracy is claimed)

Each extracted statement is marked verified, not-falsified, failed,
not-formalisable, unproven, or conflict.

- **Verified** means the checker proved *the formal statement it actually
  checked*. Today that statement is a model translation of the paper. Until
  there is a fidelity check, a user-facing "Proved" or "verified" that does
  not show the formal statement next to the paper's, and the existing
  fidelity note, is stronger than the evidence (`docs/AGENT_ENGINEERING.md`
  rule 5; this gap is still open in the UI).
- **Failed** means a sympy counterexample (two independent translations, by
  design) or a conflict with a proof. It must not be used of a true
  statement that was merely mistranslated.
- **Not-formalisable / unproven / not-falsified** are not proofs and not
  refutations. They must not be coloured as a pass or a fail.

A maths check that "works" never calls a true statement failed or a false
statement verified, and it reports its hit rate on a fixed, known set of
true and false statements, including how often it cannot formalise the
ones that matter in economics papers.

### AI opinion (accuracy is not claimed)

Scores and probabilities are labelled uncalibrated opinion, not a
forecast product. The append-only ledger exists so they can be Brier-scored
later. "Works" here means the label is always present, the numbers are
never shown as green/red pass/fail, and any track record we print is from
a rerunnable command, including when the models lose to a no-information
baseline. This section is already known not to beat that baseline on the
39-claim Frontier set stored in `verify/stats_baseline.json` (ensemble LOO
Platt Brier 0.2464 vs 0.25; AUROC 0.367; human market Brier 0.1731, AUROC
0.828; stats-only logistic Brier 0.2232, AUROC 0.642). That is a reason to
keep the disclaimer, not a reason to treat the code or maths claims as
settled.

### Platform and hosting (not a live service)

`platform/` is a local prototype: earn-only credits, a hash-chained
prediction ledger, Brier weights, and stub payments and identity. "Works"
for a public product would be a separate question (real identity, no
silent money movement, a sandbox review). It is out of scope until the
owner re-opens hosting.

## 2. What the current tests actually prove

The AGENTS.md suite collects **104** test methods: 16 in `platform/tests`
and 88 in `web/tests`. The 13 Nov re-review recorded 101; two unit tests
for a missing-Ollama skip were added afterwards. A green run proves those
assertions, on the fixtures they use. It does not prove the judgements
are right on papers Yachaywasi has not already been tuned on.

| Band | Tests (approx.) | What a pass proves | What it does not |
|---|---|---|---|
| Platform rules | 16 (`test_core.py`) | Credits, expiry, waivers, dispute awards, hashed identity, ledger chain, Brier weights, collusion/bot flags, no post-resolve scoring, assignment exclusions, all match the written spec | That a review platform would work with real people, real money, or real collusion |
| Web e2e / safety | 12 (`test_e2e.py`) | Auth, forged cookies, bad uploads, zip bombs and traversal, sandbox containment of malicious code and secrets, credit and queue and restart and timeout behaviour | Anything about a paper being right or wrong |
| Honesty of copy and policy | parts of `test_units.py`, plus OTS (2) | The UI does not call AI scores a calibrated forecast; paid models are refused; Stata/MATLAB/Julia/Octave wording is accurate; a dry-run stamp writes no `.ots` and a real stamp will not submit without `VERIFY_OTS_OWNER_YES` | Product accuracy |
| Differ and scorer plumbing | `test_compare.py` (5), `test_score.py` (3), ledger tamper tests | Number alignment, schema reading, post-resolve exclusion, chain detection | That a real package is judged correctly |
| Security gates for maths | parts of `test_units.py` | Hostile `parse_expr` payloads do not execute; Lean rejects `sorryAx`, `native_decide`, notation preambles, unexpected axioms; compiles go through the sandbox | That translations of real theorems are faithful, or that proofs correspond to the paper |
| Small judgement units | idle-rerun, determinism, conflict/vacuous maths, a few sympy/Lean happy paths | Specific known bugs we already fixed stay fixed, on tiny fixtures we wrote | Performance on unseen faults or real papers |
| Stats, chance, hygiene, run errors | 6+4+2+2 | GRIM is not applied to continuous means; inconsistent vs consistent fixtures; star check; decoy chance baseline on constructed text; hygiene is information-only; a buried `Error in` caps the verdict; an N gap is recorded | These methods work on messy published papers, or that their pass/fail rate is known |
| Metamorphic and known-truth | 7+3+3 | On the official six tiny Python packages, correct OLS and FE get `reproduced+invariant`, and the four planted faults (hard-coded table, unsorted lag, absolute threshold, ignored data) do not; the planted-shift recovers on correct OLS and not on a hard-coded table; `bench_planted.py` still prints `0 of 4 faulty pass clean, 0 of 2 correct flagged` | That the same checks catch **other** fault classes, or faults in real packages. These four faults are the ones the checks were designed to catch. The `BENCH_BEFORE.txt` assertion only checks a committed string, it does not rerun the old tool |

The last row is the only current evidence that bears on "is this package
wrong even though it reproduces its own table?" It is **in-sample and
self-referential**: the fixtures, the checks, and the regression test were
built together (backlog items 10 and 11). That is a good engineering test.
It is a weak scientific test.

Two other honesty gaps already recorded and still open:

- The demo's 492 matched numbers were not re-checked for files the rerun
  never rewrote (backlog, "What was not verified"), other than the idle-rerun
  unit test on a toy script.
- Maths "Proved" in the UI can still outrun the fidelity note.

A previous, **incomplete** `bench_math.py` run left on the box
(`/work/repro/bench_math.json`, 14 of 16 canned statements, not
committed in this repository) marked 8 of 12 true statements verified and
called **one true statement failed** (Cobb–Douglas homogeneity of degree
one). That is not an official committed result and may predate later
maths-check changes. It is enough to treat a full, current rerun as
urgent, because a true-failed call is a product-accuracy failure.

## 3. Stronger evidence, ranked

Ranked by how much a result would change a go/no-go decision, per unit of
effort, on the box, with free tools only. Every metric below is to be
filled from a real run, never typed in.

| Rank | Method | Exact metric | Pass bar that would support "it works" | Data / how | Free, on the box? |
|---|---|---|---|---|---|
| 1 | **Seeded-error / mutation bench** (held-out). Start from a correct tiny package. Type A: edit the script, keep the correct shipped table. Type B: edit the script and regenerate the table, so the package is internally consistent but wrong. Type C: correct packages and benign edits. The original four planted faults are reported as an in-sample reference and are **not** counted in held-out recall. | Type A recall = share of pre-declared result-changing mutants with verdict ≠ reproduced. Type B recall = share of pre-declared `should_detect` mutants that lose the clean top tier **or** get `known_truth = not-recovered` **or** a non-reproduced verdict. Information-only flags (`n_gap`, hygiene) do not count as a product detection. Type C false-alarm rate = share of the declared clean set that is flagged. Inter-run: two independent runs of each clean package agree on verdict, tier, and known-truth status. | Type A recall **100%**. Type C FPR **0%** on the declared clean set. Type B held-out recall **≥ 80%**, with a case-by-case table (a miss on a pre-declared `may_miss` class is a documented limitation, not a silent pass). Inter-run disagreements **0**. This bar is necessary, not sufficient, for going public. | Generator in `verify/bench_mutate.py`, official fixture data plus a few richer columns. No model calls. | Yes. No Pantera slot needed. |
| 2 | **Maths known-truth bench**, completed and current. | On the 16 canned statements (12 true, 4 false) in `verify/bench_math.py`: `wrong_calls` (true marked failed, or false marked verified); `true_verified`; `false_caught`; counts of not-formalisable / unproven / not-falsified. | **`wrong_calls` = 0**. True-verified and false-caught rates published as they are, including economics statements the tool cannot formalise. Any true-failed result is a no-go until fixed or until "failed" is no longer shown without the translations that produced it. | Already in-repo. Run with the current `math_check.py`, free models only (`pantera` via the shared limiter at `/work/ecc-jobs/repo/ops/pantera_slot.py`, at most 4 concurrent for this job, or local Ollama). Resumable. | Yes, free models only. A full run is hours, not minutes, because each statement may try Lean. |
| 3 | **External ground-truth packages** Yachaywasi did not design around. | On a frozen list of real replication packages with an external outcome (independent reproduction success or failure; a documented coding error that still ships a matching table; a retraction or erratum that affects a headline number): false-pass rate of `reproduced` / `reproduced+invariant`, false-fail rate on packages independently reported as reproducing, and not-runnable rate. | Enough cases to put a useful interval on the Type-B-style false-pass rate; a pre-registered list, no dropping of misses. A public "it works on real papers" sentence needs this. A reasonable first target: at least ~20 packages with a documented external outcome, including some known coding-error cases that reproduce their own outputs (the situation described in Brodeur et al. 2026, the motivation for items 10 and 11). | Public replication archives and published error audits (AEA/data-editor reports, Brodeur-style cases, I4R replications, retraction/erratum lists). Use only packages that are already public. Do not scrape closed data or invent outcomes. | Partly. Assembly and review are the cost, not model fees. Some packages are Stata-only (honestly not-runnable under owner decision 3) and must be reported as out of scope, not as successes. |
| 4 | **Metamorphic tests on real packages**, not only the six toys. | Same invariants as `verify/metamorphic.py`, plus agreement across two of our own reruns, on every tractable public package we already have (the demo paper; the second Zenodo notebook package in `docs/REPRO_PLAN.md` §9; later admissions). | No inter-run disagreement. Invariant violations on packages we believe are correct are either confirmed as real issues or added to the documented limitation list (the backlog already warns that a legitimate `age ≥ 18` filter trips `unit_rescale`). | Packages already public; no new licence. | Yes, wall-clock bound per package (`VERIFY_META_MAX_SECONDS`). |
| 5 | **Inter-run stability** of the full `verify/run.sh` (code + maths + referees). | Same inputs, two runs: identical code verdict and tier; identical maths statuses when Lean/sympy are deterministic; referee probabilities may move, and must not be treated as stable. | Zero disagreements on code and on maths statuses. Referee movement is recorded, not barred. | Demo package and the mutation clean set. | Yes. Referee calls, if used, take a Pantera or Ollama slot (cap 4 for this work). |
| 6 | **Calibration curves** for AI opinion, and **blind comparison** to independent reviewers or other models. | Brier, reliability diagram, AUROC vs the no-information, stats-only, and human-market baselines already in `verify/stats_baseline.json`, on a pre-registered claim set. Rank correlation with human 1–5 scores once humans exist. | Not a bar for the accuracy claims. A later bar for ever describing the probabilities as forecasts would be: Brier reliably better than 0.5 and than stats-only, with a CI that excludes no improvement, on a set that was not used to tune the prompt. That bar is **not** met today. | Frontier 39-claim set (already used; treat as in-sample for any later prompt change) plus a new held-out claim set. | Yes, free models only. Do not use paid frontier models (owner decision 1). |
| 7 | **Adversarial red-teaming** of the report and the sandbox. | Prompt-injection in visible and hidden PDF text (rule 4 in `AGENT_ENGINEERING.md`); packages that almost reproduce (idle writes, nondeterminism, errors mid-log); Lean axiom or statement tricks; zip/symlink/resource attacks already in e2e. Metric: attacks missed / attacks tried, and whether a miss changes a user-visible verdict. | Zero misses that would flip a verdict or leak a secret, on a written attack list. Residual UI or prompt-delimiter gaps stay in the no-go list until closed. | Written attack list plus the existing e2e fixtures. Hidden-PDF tests need `guard.py` and a few crafted PDFs. | Yes. No external send. |

What this ranking is not: a licence to keep mutating until the number looks
good. The mutation catalog is declared before the run. Adding a new check
and then counting the fault it was written for as held-out recall is the
same self-reference we already have with the four planted fixtures.

## 4. Go / no-go for going public

Yachaywasi stays private until the owner says otherwise. The criteria below
are the evidence bar for asking that question, not a substitute for it.
A public demo page, a public repo, a real OpenTimestamps stamp, a sign-up,
or any host beyond `127.0.0.1` each still needs its own logged yes.

**Go, as a private tool whose public description we would stand behind,
only if all of these hold:**

1. Security and honesty tests in the AGENTS.md suite are green, including
   sandbox, secret stripping, and "AI opinion is uncalibrated".
2. Seeded-error Type A recall is 100%, Type C FPR is 0% on the clean set,
   Type B held-out recall is at least 80%, and every miss is in a written
   limitation (not an unmeasured hole). Inter-run code disagreements are 0.
3. A current `bench_math.py` run has `wrong_calls = 0`. The UI shows the
   formal statement next to the paper's whenever it says Proved or
   verified, until a fidelity check exists.
4. At least one external, pre-registered real-package set has been scored
   and the false-pass / false-fail / not-runnable rates are in the public
   caveat.
5. Public copy still says: reproduced is not "the analysis is correct";
   failed is not misconduct; AI scores are opinion; the platform is not a
   live paid service.
6. Known limitations measured in (2)–(4) are listed in that caveat
   (candidates already visible on paper: legitimate absolute thresholds;
   linear-in-`y` specification errors the planted shift will still
   "recover"; lag-direction errors if invariants do not catch them).

**No-go if any of these hold:**

- A true mathematical statement is marked failed, or a false one verified,
  and that path is still what a user would see.
- Held-out Type B detections are only the original four planted fault
  classes, or recall is below the bar and the misses are not documented.
- There is no external real-package measurement at all, and we nonetheless
  want to say the tool works on papers.
- The public page would let a user read "reproduced" or "Proved" as "this
  paper is correct", or read free-model probabilities as calibrated
  forecasts.
- Any security test fails, or a real OpenTimestamps stamp or a public host
  would be required to tell the story and has not been approved.

Green unit tests alone are a no-go for going public.

## 5. What to run first

1. **The held-out seeded-error bench** (`verify/bench_mutate.py`). Highest
   value per hour: it tells us whether items 10 and 11 generalise beyond
   the fixtures they were built with, and it needs no model, no network,
   and no public data. Started in the same change as this note.
2. **A current, complete `bench_math.py` run** on the 16 statements, then
   triage of any `wrong_call` (including a re-check of the earlier
   Cobb–Douglas failure if it recurs). After that, start assembling the
   external real-package list (item 3 in the table). That external set is
   more decisive than either bench, but it cannot be done honestly in a
   short box session.

## 6. Started this session, and the first run

- `verify/bench_mutate.py` — resumable Type A/B/C catalog and runner.
- `web/tests/test_mutate.py` — sanity tests that the runner classifies a
  Type A miss, a Type B in-sample catch, and a clean Type C package, not
  a pin of the held-out recall (that number has to come from the job).
- First real run, 13 Nov 2026, recorded in
  `verify/fixtures/mutations/RESULTS.json` and summarised in
  `RESULTS.md`. A box runner exists at
  `/work/ecc-jobs/rivendell_mutate/run.sh` (no Pantera slots). The
  catalog-fix leftovers of an earlier attempt were discarded; only the
  post-fix run is recorded.

Headline of that run (pre-declared bars in brackets):

- Type A recall 7/7 = 1.00 (bar 1.00).
- Type C false-alarm rate 0/7 = 0.00 (bar 0.00). Inter-run disagreements 0.
- Type B held-out recall, required cases, 6/7 ≈ 0.86 (bar ≥ 0.80).
- Type B held-out `may_miss` cases 2/7 ≈ 0.29. In-sample four planted
  faults still 4/4.

The one required miss is `B_ols_hardcode_intercept`: a correct slope with
the intercept written as 0 still gets a clean top tier and a recovered
planted shift, because `x` is mean-zero. Of the seven pre-declared
`may_miss` cases, a wrong fixed-effects grouping, pooled OLS instead of
fixed effects, a sample filter on `y`, and a wrong lag after a correct
sort all still look clean. A legitimate `x >= 2` filter is flagged by
`unit_rescale`, as already warned in the backlog; a filter on `age` or on
a binary `treated` flag was not.

These bars on a tiny synthetic catalog are not a go for going public.
The next measurements are a current `bench_math.py` run and an external
real-package set.

## 7. Second round (13 Nov 2026, still private)

Detectors added for holes the first 33-case bench found, plus honest
limitations where a detector would have to guess the intended specification.
A much larger mutation catalog and a maths catalog were frozen *before*
scoring (hashes below). Scoring jobs are box-local, resumable, and not a
public step.

### Detections

- **Hardcoded intercept on a mean-zero regressor.** New metamorphic test
  `y_shift`: add 1 to `y`. For a linear model that prints an intercept,
  every number must stay put or move by 1, *and* at least one number must
  move by 1. A frozen intercept fails this. Within estimators that do not
  print an intercept may leave every number unchanged.
- **Sample filter on the outcome.** Rank filters such as `y < median(y)`
  are invariant to a uniform shift, so `y_shift` cannot catch them. A
  static `outcome_filter` check withholds the top tier when the script
  filters on the outcome, except the usual positivity cut before
  `log`/`sqrt`, which stays information-only.
- **Wrong lag that uses the future.** A static `lookahead` check flags
  `.shift(-…)` and `lead(` and withholds the top tier, worded "needs a
  human look". Legitimate event-study leads would be flagged too; that is
  a documented limitation of the check.
- **Filters on `age` or `treated`.** These are now listed under
  `sample_restrictions` as information only and do **not** withhold the
  top tier. A legitimate `x >= 2` filter is still caught by `unit_rescale`
  (unit dependence of the regressor), which is a different issue from "a
  sample restriction exists".

### Honest limitations (no detector)

- **Wrong fixed-effects grouping** (time vs entity) and **pooled OLS
  instead of FE** are specification choices. The package remains linear in
  `y` and passes the invariants. The tool cannot know the intended
  grouping without reading the paper, so these stay documented misses, not
  silent claims of detection.
- **Lag length** (`shift(2)` vs `shift(1)` after a correct sort) is
  likewise a specification choice; only a future/lead is treated as a fault.
- **A scientifically intended absolute threshold on `x`** (for example
  age ≥ 18 when `x` is age) still trips `unit_rescale`. That remains a
  known false alarm of the unit check, listed in the caveat, not quietly
  "fixed" by weakening the check.

### Frozen catalogs (hashed before any score)

- Mutation v2: 796 cases — 538 scored mutants, 45 pre-declared
  specification limitations, 213 clean controls. SHA-256
  `3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e`
  (`verify/fixtures/mutations/CATALOG_V2.sha256`). First pushed in
  `061e6e8`. Recall and false-alarm rates, with 95% Wilson intervals, are
  reported on this catalog separately from the original 33-case set.
- Maths: 322 statements — 170 true, 152 false, including the official 16.
  SHA-256
  `562ca9a63ab83e4f545130e9f5bc54d580a7775534d0c655cf451e2b343a936a`
  (`verify/fixtures/math_bench/CATALOG_V1.sha256`). Scored with the
  official `math_check.py` (free models only, at most 4 concurrent through
  the shared limiter).

### Before / after on the original 33-case catalog

From `RESULTS.md` (before) and `RESULTS_V1_AFTER.md` (after `e42840b`):

| Metric | Before | After |
|---|---|---|
| Type A recall | 7/7 = 1.00 | 7/7 = 1.00 |
| Type C false-alarm rate | 0/7 = 0.00 | 0/7 = 0.00 |
| Type B required recall | 6/7 ≈ 0.86 | 9/9 = 1.00 |
| Inter-run disagreements | 0 | 0 |

The previous required miss (hardcoded intercept) is now caught by
`y_shift`. The outcome-median filter and the future lag are now caught
too. Age and treated filters stay clean. Time-vs-entity FE, pooled OLS
instead of FE, and lag length remain undetected and are listed as
limitations, not as product detections. `x >= 2` is still flagged by
`unit_rescale`.

The official v2 mutation rates are in the next subsection. The 322-statement
maths catalog is still being scored on the box (resumable job in `resume.d`).
Its headline rates will be written only from that run.

### Official v2 catalog scores (13 Nov 2026, 17:01 Europe/London)

From `verify/fixtures/mutations/RESULTS_V2.md`, catalog SHA-256
`3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e`.
0 runner errors after a harness fix: four catalog *templates* used a
non-raw string, so `\n` became a real newline and `main.py` had a
`SyntaxError`. That is a catalog-template bug, not a Yachaywasi miss.
The frozen catalog hash is of script *names* and did not change.
Invalid Type A not-runnable “hits” and runner-error rows were stripped
and re-run under the fixed templates before these rates were written.

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 194/194 | 1.000 | [0.981, 1.000] |
| Type B required recall | 247/261 | 0.946 | [0.912, 0.968] |
| Type B may-miss recall | 30/83 | 0.361 | [0.266, 0.469] |
| Type C false-alarm rate | 20/213 | 0.094 | [0.062, 0.141] |
| Overall mutant recall | 471/538 | 0.875 | [0.845, 0.901] |

The 14 required Type B misses are all `B_ols_corr_as_coef` (correlation
reported as the coefficient, table regenerated; internally consistent;
`known_truth` not-applicable; `y_shift` passes). The 14 Type A siblings
are all hits.

The 20 Type C false alarms are all first-difference clean controls
(`fd_correct`, `fd_comment`, seeds 401–410). `y_shift` expects the
intercept to move by 1 after adding 1 to levels `y`, but
first-differencing cancels that shift. The check already skips lags and
log/sqrt of `y` for the same reason. This is a product false alarm, not
a dirty control. The other 193 Type C cases were clean.

## 8. External real-package set (pre-registered 13 Nov 2026, still private)

The mutation and maths benches, even at a few hundred cases, are still
synthetic. The decisive next test is a set of *real* replication packages
with publicly documented ground truth.

### Frozen universe (before any score)

`verify/external_bench/manifest_v1.json`, SHA-256
`90fdd0870650453d7e53503a631b384bde3dc7b57eac9031b592ac06446b9c5f`.

- 110 studies from Brodeur, Mikola, Cook, Fiala et al. (2026), *Nature*
  652(8108): 151–156, using the public supplementary list of articles and
  reproduction reports
  (https://lachlandeer.github.io/uploads/nature_app_2026.pdf).
- 67 I4R reports covering 64 *Psychological Science* articles from
  Brodeur, Baki, and Fazio (2026), I4R DP 326, Appendix B
  (https://www.econstor.eu/bitstream/10419/344024/1/I4R-DP326.pdf).

Only public, read-only sources. No sign-ups. Packages whose licence
forbids redistribution are not committed; a fetch script plus SHA-256
is stored instead. A login wall is recorded as `login_required` and the
package is left unscored.

### Cited labels (before any score)

First freeze, SHA-256
`4ad9edd527d3412b7884793b8db7d5ea17b5e774cc39291b7772d1c3d11eeae8`
(12 `error_present`, 6 `clean_reproduced`, 1 `transcription_only`).

Expanded freeze of the same `labels_v1.json` (still before any score),
SHA-256
`e2340c8be50d02ce5c1b4cfa7b22634d7ad8395342c8ba975a511837b44dbe53`.

| Label | n | Rule |
|---|---|---|
| `error_present` | 35 | A public I4R report or Nature SI entry states that a coding error was found, with the quote stored |
| `clean_reproduced` | 24 | The report states the main results were reproduced *and* that no coding errors were found (or an equivalent wording, quoted) |
| `transcription_only` | 1 | Rounding/transcription only; excluded from primary error-present recall |
| unlabeled | 117 | No explicit quote, or the report was reviewed and left unlabeled for a recorded reason |

The error-present half of the ≥30 + ≥30 target is met. The clean half is
not. Public frozen reports were read until they ran out: 100 of 110
Brodeur SI reports and 59 of 67 Psychological Science Appendix B reports
have harvested text. Of the remainder, some have no public report URL,
two Social Science Reproduction links 404, one OSF PDF returned 403, one
OSF node has no PDF, several OSF nodes return HTTP 401 (private, no
login), and a few SI entries were already labeled from the SI blurb.
Cases that only “successfully reproduced” without an explicit no-coding-error
sentence, or that called a mismatch a typo/exposition/survey-instrument
issue, were left unlabeled. No ground truth was invented. Scoring has
therefore not started.

Public Dataverse deposits are now fetched through the dataset zip API,
and public Zenodo records through the files API, with no account. Payloads
and hashes stay in the box-local cache; login-walled openICPSR packages
remain recorded as `login_required`.

### Pre-registered metrics

- Detection rate: flagged / n among runnable `error_present` packages,
  with a 95% Wilson interval.
- False-alarm rate: flagged / n among runnable `clean_reproduced`
  packages, with a 95% Wilson interval.
- Not-runnable (Stata/MATLAB-only, no entry point, missing data, login
  wall) reported separately, not as a detection or a false alarm.

A package is flagged if the official code check withholds the top tier
for a reason other than an information-only note. Many documented
coding errors remain computationally reproducible; a number-differ
against the paper is expected to pass on those, so this set is a test of
the harder checks.

Scoring has not started. The official runner refuses to score until the
labeled set reaches ≥30 + ≥30, unless an operator later overrides that
guard in a dated commit.

## 8. Third Pareto round (13 Nov 2026, still private)

Two product changes, then a new held-out catalog frozen and hashed
*before* any score that uses them. Official v2 rates in section 7 stay
the pre-fix record; v2 is rescored under the new detectors and reported
separately from v3.

### Product changes

- **`y_shift` on first differences and growth rates.** A uniform location
  shift of levels `y` is cancelled by a first difference (`Δ(y+1)=Δy`)
  and is not a location shift after a growth rate or ratio. The v2 Type C
  false alarms were all `fd_correct` / `fd_comment` cases flagged on
  `y_shift`. The check is now skipped when the script differences or
  takes a growth rate of `y`, the same way it already skips logs, square
  roots, and lags of `y`. Ranks and demeaning / within transforms remain
  subject to the check: a uniform shift of `y` must not change the
  rank- or demeaned-`y` slope.
- **Correlation reported as a coefficient.** Type B `ols_corr_as_coef`
  writes `corr(x,y)` into a regression-style table and never calls
  `smf.ols` / `lm` / `feols`, so `known_truth` was `not-applicable`
  ("no formula found") on every v2 required miss. The check now infers
  `y ~ x` from a regression-style output table that has an Intercept and
  exactly one data-column term, and plants the usual shift. A correlation
  does not move by `δ`. The check still assumes an unstandardized linear
  slope: it is skipped when the script ranks `y` or `x`, or takes a
  growth rate of `y`, so those Type C transforms are not false alarms.
  First differences are *not* skipped, because the FD slope of `Δy` on
  `Δx` does move by `δ`.

### Frozen mutation catalog v3 (hashed before any v3 score)

144 cases, new seeds (ols 1101–1112, fe 1201–1212, fd 1401–1412) and new
templates, with no case-id or seed overlap with v2. SHA-256
`a83cb87d947ea1015f1e5ca313be1f1393403fdcee8dccca189de1b06f67b688`
(`verify/fixtures/mutations/CATALOG_V3.sha256`).

| Slice | n | Notes |
|---|---|---|
| Type A | 24 | `corr_as_coef` and `corr_as_coef_manual` (Pearson via centred products, no `corrcoef`) |
| Type B required | 24 | same two reporting errors, table regenerated |
| Type C | 96 | `ols_correct`, `ols_demean_both`, `ols_rank_yx`, `fe_correct`, `fe_within_correct`, `fd_correct`, `fd_comment`, `fd_growth_correct` (12 seeds each) |

The v2 catalog hash is unchanged
(`3b8cf724bd8b7b69d2a6900e9a63c1f721cfb79ac87cd7d1c9b2012c4fe2ea8e`).

### Official v2 rescore (13 Nov 2026, 17:44 Europe/London)

Catalog hash unchanged. Details in
`verify/fixtures/mutations/RESULTS_V2_RESCORE.md`. The pre-fix official
v2 rates in section 7 and `RESULTS_V2.md` are kept.

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 194/194 | 1.000 | [0.981, 1.000] |
| Type B required recall | 247/261 | 0.946 | [0.912, 0.968] |
| Type B may-miss recall | 30/83 | 0.361 | [0.266, 0.469] |
| Type C false-alarm rate | 0/213 | 0.000 | [0.000, 0.018] |
| Overall mutant recall | 471/538 | 0.875 | [0.845, 0.901] |
| Limitations flagged | 0/45 | 0.000 | [0.000, 0.079] |

Type B required recall is the same headline rate as the pre-fix run, but
the 14 misses changed: all 14 `corr_as_coef` cases are now hits, and all
14 `first_diff_by_x` cases (previously hits) are now misses, because
`y_shift` is skipped whenever the script differences `y`. Type C
false alarms fell from 20/213 to 0/213 (the first-difference clean
controls). 0 runner errors.

### Official v3 (13 Nov 2026, 17:50 Europe/London)

Scored after the catalog was frozen and hashed (`5bb49fd`). Details in
`verify/fixtures/mutations/RESULTS_V3.md`.

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 24/24 | 1.000 | [0.862, 1.000] |
| Type B required recall | 24/24 | 1.000 | [0.862, 1.000] |
| Type C false-alarm rate | 36/96 | 0.375 | [0.285, 0.475] |
| Overall mutant recall | 48/48 | 1.000 | [0.926, 1.000] |

All correlation-as-coefficient Type A/B cases (existing template and a
manual Pearson formula) are hits. All 36 Type C false alarms are the new
location-invariant y-transform controls (`ols_demean_both`,
`ols_rank_yx`, `fe_within_correct`): a uniform shift of `y` leaves every
printed number unchanged, and `y_shift` still requires that an intercept
move by 1. First-difference, growth-rate, ordinary OLS, and ordinary FE
clean controls (60/96) do not false-alarm. 0 runner errors.

### Manifest v1.1 amendment (13 Nov 2026, before any external score)

The v1 universe (177 packages, SHA-256
`90fdd0870650453d7e53503a631b384bde3dc7b57eac9031b592ac06446b9c5f`) is
unchanged. A dated amendment adds 12 packages from additional public I4R
discussion papers that were not already in that universe, each with an
explicit no-coding-errors sentence quoted in `labels_v1.json`. New
manifest SHA-256
`e9993a59c4466df34d58455a179c19d0fcd3aa393992b143ee0ae57218d73233`.
New labels SHA-256
`04d0608bfbe8a0d3ae120184ecf271c345a9120cccb2e519390e27baccb4c231`.

Labeled counts after the amendment: 35 `error_present`, 36
`clean_reproduced`, 1 `transcription_only`. The pre-registered ≥30 + ≥30
threshold is met. Two otherwise clean I4R reports (DP 99 and DP 113) were
not added, because those packages are already in the v1 universe
(`bn2026_074`, `bn2026_009`). AEA data-editor pages were checked for an
explicit “no coding errors” sentence; none was used, because the public
guidance and sample reports describe computational reproduction or an
“Accept” outcome without that wording.

Scoring, when it starts, uses this amended manifest and these labels.

The official external runner (`verify/external_bench/bench_external.py`) now
scores the labeled set once the threshold is met. Login-walled, missing-URL,
landing-page, and code-check `not-runnable` (Stata/MATLAB-only, no entry
point) cases are reported separately and are not counted as detections or
false alarms. The flag rule is the same product signal as the mutation
bench. Public OSF deposits are fetched through the storage zip API, with no
account, alongside the existing Dataverse and Zenodo public APIs.

### Official external scores (13 Nov 2026, 17:22 Europe/London)

Scored after the v1.1 label amendment (`ece889c`), against manifest
SHA-256 `e9993a59c4466df34d58455a179c19d0fcd3aa393992b143ee0ae57218d73233`
and labels SHA-256
`04d0608bfbe8a0d3ae120184ecf271c345a9120cccb2e519390e27baccb4c231`.
Details are in `verify/external_bench/RESULTS_V1.md`.

All 72 labeled packages were scored. **0 were officially runnable**, so
the detection rate and the false-alarm rate are both undefined (0/0), not
0%. Not-runnable reasons: login wall 29, no public URL 17, no recognised
entry point 13, Stata-only 8, Stata main script plus other code without a
recognised entry 4, zip above the official size limit 1.

## 9. External runner amendment v1.2 (pre-registered 13 Nov 2026, Europe/London)

Written down and committed before any rescore of the 72 labeled packages
and before any v4 mutation score. The package universe and the v1.1
labels are unchanged. The amendment itself is `docs/EXTERNAL_RUNNER_V1_2.md`.

In brief:

- R and Python entry-point detection is widened (stem names such as
  `run_me` / `replication_code`, README-declared order, numbered
  scripts, a single analysis script, R Markdown, plus the existing
  exact names and Makefile). Working directory follows the README or
  a root `data/` directory. Missing packages may be pre-installed from
  public CRAN or PyPI only, into a box-local cache that is bind-mounted
  into the sandbox. No GitHub remotes, no logins.
- Native Stata remains not-runnable inside `plan()`. Stata-only counts
  are reported separately.
- A Stata translation path, implemented as a wrapper around the official
  check, may translate the labeled Stata-primary packages (cap: 12 this
  wave, one attempt plus one syntax-only retry, one long-context Pantera
  slot, anonymous prompts). Pass: official rtol 1e-6 against shipped
  numeric outputs when they exist, otherwise official `paper_match` with
  `found == of` and `of >= 1`. Failure is **not reproduced**. Every such
  result is labelled `run_kind: "translated"` and is scored and reported
  separately from native runs, with Wilson intervals on each arm.
- Detector changes in the same commit, validated on a new frozen v4
  catalog (new seeds, hashed before scoring): `y_shift` runs in invariant
  mode for demean/rank/within (unchanged is a pass); a new static
  `wrong_index_diff` check recovers `first_diff_by_x`.


### Official v4 (13 Nov 2026, 18:10 Europe/London)

Scored after the catalog was frozen and hashed (`451fdc7`). Details in
`verify/fixtures/mutations/RESULTS_V4.md`.

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Type A recall | 36/36 | 1.000 | [0.904, 1.000] |
| Type B required recall | 36/36 | 1.000 | [0.904, 1.000] |
| Type C false-alarm rate | 0/96 | 0.000 | [0.000, 0.038] |
| Overall mutant recall | 72/72 | 1.000 | [0.949, 1.000] |

All `first_diff_by_x` cases are hits via `wrong_index_diff`. The demean,
rank, and within-FE Type C controls that false-alarmed on v3 are clean.
0 runner errors.
