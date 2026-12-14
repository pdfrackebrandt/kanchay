# Verifier backlog, 12 Nov 2026

Written by Claude (architect) at the owner's request. Planned by Grok Bot, implemented by OpenCode.
17 items. Do one per branch, in the order of the table. Each ships a test that fails before and passes after.

## Why

A "reproduced" verdict says the code regenerates the shipped numbers. It does not say the code computes the
right thing. An audit of 110 published economics and political science studies found coding errors in 26, some
in packages that reproduce exactly (Brodeur et al. 2026, https://meta-analysis.cz/reproducibility/paper/). A
certification that only diffs numbers certifies those too. Items 10 and 11 add checks that need no reference
answer and no model. Items 1 to 4 come first because three are security holes and one makes "reproduced"
unsafe to print today.

## Rules for every item

- `docs/OWNER_DECISIONS.md` and `docs/AGENT_ENGINEERING.md` bind. Nothing here deploys, buys, posts or contacts
  anyone. Free models only. Stata translation stays off (owner decision 3). Referee output stays labelled
  opinion (owner decision 1).
- Line numbers are from commit 7a50d13. Confirm them before editing.
- AGENTS.md rule 3 lists the test commands by file. Every new test file an item names is added to that list in
  the same change, or it will never run.
- The existing `verdict` strings in `code.json` and `report.json` keep their meaning. New information goes in
  new keys, so `report.py`, `web/ui.py` and `web/tests/test_e2e.py` keep passing.
- Some findings were read from the code and not executed, because bwrap and Lean were not on the audit box.
  Each such item says so. Reproduce the fault in a test first; if it does not reproduce, write that down and
  close the item.

## Order

| # | Item | Size | Kind |
|---|---|---|---|
| 1 | [x] Model output reaches `parse_expr` and can run code | S | security |
| 2 | [x] Package code inherits the caller's environment, keys included | S | security |
| 3 | [x] Lean compile is unsandboxed; axiom and statement leaks | M | security, correctness |
| 4 | [x] A script that does nothing is marked "reproduced" | S | correctness |
| 5 | [x] A referee can predict after the outcome is known | S | correctness |
| 6 | [x] `score.py` cannot read what the referee now writes | S | correctness |
| 7 | [x] Maths verdict hides conflicts and accepts vacuous translations | S to M | correctness |
| 8 | [x] No check that a rerun is deterministic (REPRO_PLAN section 4, unbuilt) | M | correctness |
| 9 | [x] Five small verdict fixes | S each | correctness |
| 10 | [x] Metamorphic checks and a tier above "reproduced" (after 11 part A) | M | new check |
| 11 | [x] Known truth test and planted fault fixtures | M | new check, benchmark |
| 12 | [x] Chance baseline for the paper cross check | S to M | honesty |
| 13 | [x] Reported statistics section (GRIM, coefficient and standard error consistency) | S | new check |
| 14 | [x] Run error scan and sample size reconciliation | S | new check |
| 15 | [x] Package hygiene lint | S | information |
| 16 | [x] One home for `verify/` | S | housekeeping |
| 17 | [x] External timestamp for the ledger head (script + dry-run; real stamp still needs an owner yes) | S | needs an owner yes first |

---

## 1. Model output reaches `parse_expr` [done]

Where. `verify/math_check.py:13` (`SAFE`), `:67`, `:74-77`.

Problem. `lhs`, `rhs` and the conditions come from a model that read paper text, and go to sympy's
`parse_expr`, which evaluates Python. `SAFE` allows letters, digits, parentheses, commas and `+`, and the
parser keeps Python builtins callable. The audit ran it on sympy 1.14: an expression built from `chr()` calls
inside `eval(...)` passed `SAFE` and executed, and one built the same way read a file. `math_check.py` runs on
the host, outside the sandbox, with network. Paper text is untrusted, so this is a prompt injection path to
code execution.

Change. Before `parse_expr`, collect names with `re.findall(r"[A-Za-z_]\w*", s)` and return
`not-formalisable` with why `"unknown name"` for any name that is neither a declared symbol nor in a fixed
whitelist: `sqrt, log, exp, Abs, Min, Max, sin, cos, tan, pi, E`. Strip numeric literals first, so the `e` in
`1e-3` is not read as a name. Apply to `lhs`, `rhs` and each condition (conditions are checked today only
after `<`, `>` and `=` are stripped). Pass a `global_dict` that holds those names plus the five the parser's
own transformations emit: `Integer`, `Float`, `Rational`, `Symbol`, `Function`. Without those five,
`parse_expr("x**2 - y**2")` raises `NameError: name 'Integer' is not defined`. With them, an `eval(...)` in the
input becomes an inert symbol.

Accept. A unit test feeds both payload shapes through `_sympy_once` with `llm.ask` stubbed and asserts
`status == "not-formalisable"` and that a sentinel file was not read. `x**2 - y**2 == (x-y)*(x+y)` still
returns `verified`.

## 2. Package code inherits the caller's environment [done]

Where. `verify/code_check.py:166` (`ENV = dict(os.environ)`), `:175`, `:187`; `verify/sandbox.py:26-31`.

Problem. The full environment is passed to the sandboxed process and `wrap()` has no `--clearenv`.
`OPENCODE_ZEN_API_KEY`, `VERIFY_OR_KEYFILE` and `RIVENDELL_ACCESS_FILE` are visible to untrusted package code,
which can print them into `runs[].tail` (stored in `code.json` and shown in the web UI) or into an output
file. Shown without bwrap: a package wrote the key value into `results.txt`. Under bwrap it is inferred from
the argv, not observed. `--ro-bind / /` also leaves every path outside `/workspace`, `/home`, `/tmp`
readable. `test_malicious_code_contained` does not probe `os.environ`.

Change. Port the pattern already in the ecc-research repo, `journal/sandbox.py` (the `--clearenv` block around
lines 152 to 193): `--clearenv` then an allowlist (`PATH`, `HOME`, `TMPDIR`, `LANG`, `PYTHONPATH` for the
shims, `R_LIBS*`, the thread caps), and pass that same small dict as `env=`. Add the key file's directory to
the tmpfs list when it sits outside the hidden paths (`/workspace`, `/home`, `/tmp`, `/root`, `/run` are
already tmpfs).

Accept. Extend `test_malicious_code_contained`: set `OPENCODE_ZEN_API_KEY=SENTINEL` in the server environment
and assert `"SENTINEL"` is absent from `probe.json`, `code.json` and `log.txt`.

## 3. Lean: unsandboxed compile, axiom leak, statement drift [done]

Where. `verify/math_check.py:111-115` (`_lean_compile`), `:165`, `:176-180` (`stmt_of`).

Problems, read from the code and from Lean's documented behaviour, not executed (no Lean on the audit box):
- `_lean_compile` calls `lake env lean` directly, not through `sandbox.wrap`. Lean runs `#eval` and `run_cmd`
  at compile time, so a model written file can run shell commands on the host.
- The `sorry|admit|axiom` filter uses word boundaries, so `sorryAx` passes. A file that elaborates to `sorry`
  compiles with a warning, return code 0 and no "error" text, so line 115 accepts it. `native_decide` is not
  rejected.
- `stmt_of` compares only the text between `theorem` and `:=`. Lines the model adds before the theorem
  (`local notation`, `instance`, `def`, `open ... in`) can change what the identical text means.

Change. Build the compiled file as exactly `head` plus the model's proof body (only the text after the first
`:= by` of the reply). `head` is model written too (the statement, built near lines 160 to 166 and compiled
with the fixed portfolio before any proof is asked for), so the same reject list applies to `head` before that
first compile. Reject a head or body containing `#eval`, `run_cmd`, `initialize`, `elab`, `macro`, `syntax`,
`notation`, `instance`, `axiom`, `native_decide`, `sorryAx`, `unsafe`, `implemented_by`. Append
`#print axioms <name>` and accept only when the printed set is a subset of
`{propext, Classical.choice, Quot.sound}`. Run the compile through `sandbox.wrap` with the Lean project read
only.

Accept. With `llm.ask` stubbed: a proof using `exact sorryAx _`, one using `native_decide`, one with a
`local notation` preamble and one with `#eval` all return `unproven`. A `ring_nf` proof still returns
`verified` and its result carries an `"axioms"` key.

## 4. A script that does nothing is marked "reproduced" [done]

Where. `verify/code_check.py:204-206`.

Problem. `if before[rel] != after[rel] or rel in after:` is always true inside a loop over
`set(before) & set(after)`. Shipped outputs the rerun never rewrote are compared with themselves and counted
as matches. The audit ran it: a package whose `main.py` is `pass`, with a shipped `output/table1.txt`, returned
`reproduced`, `numbers_compared 3`, `mismatches 0`.

Change. Before the run, set every snapshot file's mtime to a fixed past time with `os.utime`. After the run a
file counts as regenerated only if its mtime changed or it is new. Compare only regenerated files. Report the
rest in `res["not_regenerated"]` and `res["numbers_not_regenerated"]`. If no regenerated number exists, the
verdict is `partial` with `why = "ran cleanly but rewrote none of the shipped outputs"`.

Accept. The `pass` package gives `verdict != "reproduced"` and `numbers_compared == 0`.
`test_e2e.py::test_upload_with_code_sandboxed` still returns `reproduced`.

Then. Rerun the demo in `verify/demo/measuring_markets/` and correct the README's "492 regenerated numbers,
0 mismatches" if some of those 492 sit in files the rerun never rewrote. The audit could not rerun it.

## 5. A referee can predict after the outcome is known [done]

Where. `platform/core.py:118-125` (`predict`), `:159-163` (`brier`, `_latest`). The copy in the ecc-research
repo is byte identical.

Problem. `predict()` does not look at outcomes, and scoring uses each referee's most recent prediction
(`MAX(id)`). A prediction entered after `resolve()` scores perfectly and lifts that referee's weight. The
journal ledger already enforces the right rule (ecc-research `journal/tests/test_ledger.py`, "score uses only
pre-resolution forecasts").

Change. `predict()` raises `PlatformError("question already resolved")` when an outcome row exists. As a
second guard, `resolve()` stores the highest prediction id at that moment in a new `outcomes.pred_cutoff`
column, and `brier()` and `_latest()` pick `MAX(id)` among predictions with `id <= pred_cutoff`. Do not guard
on timestamps: `_ts` has one second precision and the test clock is frozen, so `pr.at < o.at` returns no rows
in `test_brier_and_weights`.

Accept. `resolve(...)` then `predict(...)` raises. A referee's Brier is unchanged by a row inserted after
resolution through raw SQL. `test_brier_and_weights` still gives Brier 0.01.

## 6. `score.py` cannot read what the referee now writes [done]

Where. `verify/score.py:8-11`; `verify/referee.py:53-65` (`ledger_append`) and `:98-100` (the call).

Problem. `ledger_append` writes one line per question with keys `claim_id, model, probability, paper_sha256`.
`score.py` reads `calls`, `referee`, `pdf_sha256`, so new lines are skipped in silence. It also requires
`isinstance(p, float)`, which drops integer 0 and 1, and it prints no interval, no count of unscored lines and
no baseline.

Change. Read both schemas. Print per referee: n, Brier, the Brier of always answering 0.5 (0.25), and a paired
bootstrap 95% interval for the difference (reuse `boot` from `bench_referee.py:13-16`), plus the unscored
count. Score only forecasts whose `time` is earlier than the outcome's date; add an optional `resolved_at` to
`outcomes.jsonl`.

Accept. Three new schema lines with matching outcomes give three scored forecasts and a printed interval. A
forecast dated after `resolved_at` is excluded.

## 7. Maths verdict hides conflicts and accepts vacuous translations [done]

Where. `verify/math_check.py:81-82`, `:188-194`.

Problem. `verdict()` returns `verified` if either checker verified, even when sympy found a counterexample
confirmed by two translations. A translation whose two sides are identical (`a*b == a*b`) or have no free
symbols is `verified`. A Lean statement with contradictory hypotheses or the conclusion `True` verifies
trivially.

Change. `verdict()` returns a new status `conflict` when `verified` and `failed` both appear. `_sympy_once`
returns `not-formalisable` with why `"vacuous translation"` when `srepr(L) == srepr(R)` or there are no free
symbols. `lean_check`, before proving, runs the fixed portfolio on the same binders with goal `False`; if that
compiles, return `unproven` with why `"hypotheses are contradictory"`. Reject a conclusion that is literally
`True`. Add `conflict` to `report.py` and to `MATH_WORDS` in `web/ui.py`.

Accept. `verdict(["failed", "verified"]) == "conflict"`. The identical sides claim is `not-formalisable`. A
statement with hypotheses `0 < x` and `x < 0` is `unproven`.

Note. AGENT_ENGINEERING rule 5 already names the missing fidelity check. This item is its deterministic part;
the UI note stays as planned there.

## 8. Determinism of a rerun [done]

Where. `verify/code_check.py` (run loop), `verify/sandbox.py:20` (`THREAD_CAPS`).

Problem. `REPRO_PLAN.md` section 4 says unseeded simulation is compared against its own run to run error and
marked as such. None of it is built. The pilot already met it (12 tie ordering differences in 4,461 numbers,
`REPRO_PLAN.md` section 9). Today such numbers count as mismatches and turn a sound package into `partial`.

Change. Set `PYTHONHASHSEED` explicitly in every run and record it. When the first rerun has mismatches, run
once more on a fresh copy with a different `PYTHONHASHSEED`. Numbers that differ between our own two reruns go
to `res["numbers_unstable"]` with their indices and leave `mismatches`. Add `res["hashseed"]` and
`res["deterministic"]`. Wording: `reproduced (N numbers vary run to run)`; the verdict stays `partial` unless N
is 0.

Accept. A fixture printing unseeded `random.random()` gives `numbers_unstable == 1` and `mismatches == 0`. A
fixture with a fixed wrong number still gives `mismatches == 1`.

## 9. Five small verdict fixes [done]

- `numdiff.compare` is positional (`verify/numdiff.py:16-19`). One extra number in the rerun, such as a
  timestamp, shifts every later pair and turns a sound package into `failed`. Align the two token lists with
  `difflib.SequenceMatcher` first; unmatched tokens still count as mismatches. The callers already add
  `abs(n_orig - n_rerun)` (`code_check.py:202`, and `nb_cells` near line 114); drop that term once `compare`
  counts unmatched tokens itself, or one extra token costs two.
  Accept: `compare("1 2 3", "9 1 2 3")` leads to a total of 1 mismatch in `code.json`, not 3 or 4.
- Entry points (`code_check.py:125-149`). Julia is counted as a language but `plan()` never runs it, though
  `REPRO_PLAN.md` section 2 calls it eligible. `reproduce.sh` and `Makefile` are also missing. Add them; report
  `not-runnable (julia not installed)` cleanly when absent.
- Collusion false positive (`platform/core.py:192`). Correlation is set to 1.0 when either referee's answers
  have zero variance, so two honest referees who always answer 0.5 are flagged (shown on the real class).
  Correlation is undefined there: do not flag a pair on correlation when either side has zero variance. A
  constant forecaster is handled by the Brier weight, not by the collusion check.
  Accept: two referees who always answer 0.5 are not flagged; two with identical varied answers still are.
- Score range (`referee.py:44`). `importance`, `novelty`, `method_fit` are cast to int but not clamped to 1 to
  5, though AGENT_ENGINEERING says they are. Clamp, or null when out of range.
- Legacy ledger lines (`referee.py:74`). `verify_chain` accepts a line without `prev_hash` anywhere in the
  file. Accept such lines only before the first chained line.

## 10. Metamorphic checks and a tier above "reproduced" [done]

Depends on item 4. Uses the fixtures of item 11 part A.

Idea. Change the input data in a way whose effect on a correct analysis is known exactly, rerun, and check
the effect. No reference answer, no model, no quota. Relations follow https://arxiv.org/abs/2108.07584
(11 relations for multiple linear regression).

Where. New `verify/metamorphic.py`. Lift the execution loop (`code_check.py:165-190`) into
`_execute(root, work, kind, cmds, ENV) -> (runs, nb_pairs)` so it can run on a second copy. Hook after line
226, before the `json.dump` on line 228, only when `res["verdict"] == "reproduced"`.

Change. First a plain rerun on a fresh copy with a different `PYTHONHASHSEED` (item 8 does this only after a
mismatch, so it has not happened yet for a clean package). If its numbers differ from the first rerun's,
status `skipped`, why "not deterministic". Then up to four transformed reruns. Each transforms every CSV or
TSV input under the directories the `SKIP` regex already treats as data (`/data/`, `/raw/`, `/input/`,
`/0_raw/`). Fixed seed 0, stdlib `csv` only.
- `row_shuffle`: permute the data rows. Every regenerated number must equal the first rerun's. A violation
  means the result depends on the order of rows in the data file: unsorted lags, `head`, first differences.
- `column_reorder`: reverse the column order. The multiset of regenerated numbers must be the same; do not
  compare by position, because `y ~ .` and whole frame summaries print in column order. A violation means
  positional indexing.
- `unit_rescale` (only when item 11's regex finds a regressor `x`; otherwise `skipped`): multiply `x` by 10.
  Each number's ratio to its first rerun value must be in {1, 10, 0.1, 100, 0.01}, judged to one unit of the
  last printed digit, and zeros stay zero. A violation means the result depends on the units of x: an absolute
  threshold, `log(x + 1)`, numerical instability. Skip when the code takes `log` or `sqrt` of the column: a
  correct script then shifts its intercept by b·ln 10, which is not a power of 10. A legitimate threshold (age
  at least 18) is also flagged; that is why a violation reads "depends on the units of x, needs a human look"
  and only withholds the top tier.
- `jitter`: add seeded noise of half a standard deviation to every float column. At least one regenerated
  number must change. If none does, the outputs do not depend on the data. Skip when no input has a float
  column. (Do not use the rescale run for this: a script that never touches the rescaled column would be
  flagged.)
- Duplicating the data is reported as information only (share of numbers unchanged, doubled, or scaled by
  about 0.707), because N, F statistics, p values and degrees of freedom corrections all move for a correct
  script.

Output. `code.json["metamorphic"] = {"status": "passed" | "failed" | "not-applicable" | "skipped",
"tests": [{"name", "inputs", "numbers", "violations", "first": [...]}]}` and a new `code.json["tier"]`:
`"reproduced+invariant"` when status is `passed`, otherwise `"reproduced"`. `verdict` stays `"reproduced"`.
`report.py` and `web/ui.py` show the tier and list violations as "needs a human look", never as an error
finding.

Bound. `VERIFY_META_MAX_RUNS` (default 5, counting the plain rerun). Status `skipped` when the first rerun
took longer than `VERIFY_META_MAX_SECONDS` (default 900).

Accept. `python3 -m unittest web/tests/test_metamorphic.py`: the correct OLS and fixed effects fixtures give
`tier == "reproduced+invariant"`; the unsorted lag fixture gives a `row_shuffle` violation; the absolute
threshold fixture gives a `unit_rescale` violation; the hard coded fixture and the script that ignores its
data fail `jitter`; a package with only `.rds` inputs gives `not-applicable`.

## 11. Known truth test and planted fault fixtures [done]

Part A, the fixtures [done]. `verify/fixtures/known_truth/`: six tiny packages with simulated
data and a known coefficient, in R and Python, each shipping the table its script really produces: correct
OLS, correct fixed effects, a hard coded results script, a lag taken on an unsorted panel, an absolute
threshold filter, a script that ignores its data. `verify/bench_planted.py` prints how many of the four faulty
packages get a clean top tier and how many of the two correct ones are flagged.

Recorded before item 10 (official Python set): `4 of 4 faulty pass clean, 0 of 2 correct flagged`
(in `verify/fixtures/known_truth/BENCH_BEFORE.txt`). The four faulty packages still got a clean
reproduced verdict; that was the problem.

Recorded after item 10: `0 of 4 faulty pass clean, 0 of 2 correct flagged`
(in `verify/fixtures/known_truth/BENCH_AFTER.txt`). None of the four faulty packages get the
top tier; neither correct package is flagged.

Part B, the planted shift, per package, deterministic. New `verify/known_truth.py`. Find the first regression
formula by regex in the entry script and the files it sources (`y ~ x` in R `lm|feols|felm|ivreg`;
`smf.ols("y ~ x")` or `pf.feols("y ~ x")` in Python). If `y` and `x` are numeric columns of one CSV or TSV
input, stage a fresh copy, rewrite the column as `y + δ·x` with `δ = sd(y)/sd(x)` rounded to 3 significant
digits, and rerun the same commands. For any estimator linear in `y` (OLS, fixed effects, 2SLS) the
coefficient on `x` moves by exactly `δ`, whether `x` is an exogenous regressor or the instrumented one. Pass
when at least one regenerated number satisfies `after − before = δ` to within one unit of the last printed
digit of either number (tables are rounded, so the `numdiff` tolerance of 1e-6 is too tight here).

Output. `code.json["known_truth"] = {"status": "recovered" | "not-recovered" | "not-applicable" | "skipped",
"formula", "y", "x", "delta", "shifted": [{"file", "index", "before", "after"}], "why"}`. `not-applicable`
covers no formula found, no CSV input, a transformed outcome or regressor (`log(y)`, `log(x)`, a square
with no linear term), a lag of `y` among the regressors, or a sample filter on `y`. `not-recovered` is worded
"planted effect not recovered; expected for nonlinear models, otherwise needs a human look".
Bound: `VERIFY_KT_MAX_SECONDS` (default 900), one rerun, only after a clean reproduction.

Accept. `python3 -m unittest web/tests/test_known_truth.py`: `recovered` with `delta` present in `shifted`
for the correct OLS fixture; `not-recovered` for the hard coded fixture; `not-applicable` for a `log(y)`
fixture; `code.json["verdict"]` unchanged in all three.

## 12. Chance baseline for the paper cross check [done]

Where. `verify/code_check.py:199-201`.

Problem. `decimals_found_in_paper` counts regenerated decimals whose string appears anywhere in the paper
text. Short tokens such as `0.1` or `0.05` appear by chance in any paper, and the README quotes these counts
("28/28 in table A2").

Change. Reimplement here, in about 40 lines, the decoy method the Frontier repo uses
(`src/frontier/study.py`: `chance_coverage`, `_decoy`, `binom_tail`). `docs/FRONTIER_SYNERGY.md` says no code
is shared or moved without the owner's go; that line is about merging the ledgers, and the owner asked for
this backlog on 12 Nov, so a local reimplementation with no import and no shared module is in scope. For each
token make a decoy with the same number of decimals, moved 5% to 30% up or down at random (seeded), count
decoy hits in the paper to estimate the chance rate, and report
`paper_match = {"found", "of", "chance_rate", "p_value"}` per file with a binomial tail. Ignore tokens with
fewer than 3 significant digits.

Accept. Against a paper text of unrelated numbers, a table of three decimal values gives `p_value > 0.05`.
Against a text containing the table, `p_value < 0.001`.

## 13. Reported statistics section [done]

Where. New section D in `verify/run.sh` and `verify/report.py`. Source: ecc-research `journal/checks.py`
(`grim_test`, `check_internal_consistency`, roughly lines 333 to 460).

Problem. The verifier asks free models for `p_fabrication` ("means impossible for the sample size, totals
that do not add up") while deterministic checks for part of that already exist in the sister repo.

What exists there, exactly. `check_internal_consistency` checks a coefficient and its standard error against a
printed t statistic. It has no p value or star check. `grim_test` is valid only for means of integer data. Run
on a continuous variable it reports an impossible mean: `grim_test(2.347, 100)` says not possible, and "N = 100
... Mean log income is 9.873" comes back as a fail.

Change. Vendor the two functions with what they need (the regex constants, `CheckResult`, the `STATUS_*`
constants; drop the `urllib` and `journal.desk` imports, no network). Write
`report.json["stats"] = {"status", "evidence", "items"}` and show it as a mechanical check with the existing
"needs a human look" wording. Two additions:
- Apply GRIM only when the sentence or table row names integer data (a count, a share of a yes or no variable,
  a Likert item, "number of") and N times the number of items is below 10 to the power of the printed
  decimals. Otherwise skip the mean. This removes the false alarm above.
- New star check, from the published rule: treat each printed number as within half a unit of its last digit,
  bound |b|/SE by the extreme combinations, and flag only when the implied p interval cannot meet the star's
  interval
  (https://documentserver.uhasselt.be/bitstream/1942/42667/2/20240223_Statistical_reporting_errors_in_economics_Manuskript%2bOnline_Appendix.pdf).
  State the known false alarms in the report: one sided tests, non standard star thresholds, t values printed
  in brackets, clustered errors where the degrees of freedom are clusters minus 1.
Also port the prompt injection scan in `journal/guard.py`; it closes the open gap in AGENT_ENGINEERING rule 4.

Accept. `journal/tests/fixtures/checks/inconsistent.txt` gives `status == "fail"` and `consistent.txt` gives
`pass` through the verifier entry point. A text with "N = 100" and a continuous mean of 9.873 does not fail.
A table row `0.12 (0.10)***` is flagged and `0.30 (0.10)***` is not.

## 14. Run error scan and sample size reconciliation [done]

Problem. A script that exits 0 can still have failed: R prints `Error in` under `try` and carries on, and a
Python script can catch an exception, print the traceback and continue. REPRO-Bench lists errors left in logs
and files not where the README says as leading agent failure modes (https://arxiv.org/html/2507.18901v1).
Sample errors are the second largest category in the audit cited above.

Already built, leave alone: notebook error cells count as failed runs (`code_check.py:176-182`, `:218`).

Change. (a) After each script run, scan the full stdout and stderr and any log written during the run for
`^Error( in|:)`, `Execution halted`, `Traceback \(most recent call last\)`. Scan the full text, not
`runs[].tail`, which keeps only the last 1500 characters. A hit sets `res["run_errors"]` and caps the verdict
at `partial`. (b) Extract integers labelled `N`, `Obs` or `Observations` from the shipped table and from
`paper.txt` near the same table label; when a regenerated N differs from the paper's, add
`res["n_gap"] = [{"file", "paper", "rerun"}]`. Information only; it never changes the verdict.

Accept. A fixture whose R script prints `Error in lm.fit` in its first lines, then prints 2000 more
characters, writes its table and exits 0, is not `reproduced`. A fixture whose table says N = 480 against a
paper N = 520 carries `n_gap`.

## 15. Package hygiene lint [done]

Change. Static greps, reported as information under `code.json["hygiene"]`, never part of the verdict: one
master script present; no absolute paths or backslash paths in code; dependencies declared (`renv.lock`,
`requirements.txt`, `environment.yml`, `Project.toml`); a README that names runtime and software versions; a
seed set wherever `sample`, `rnorm`, `np.random` or `bootstrap` appears. Source for the list:
https://aeadataeditor.github.io/aea-de-guidance/preparing-replication-package.

Accept. A fixture with `setwd("C:/Users/x")` and no lock file lists both under `hygiene`.

## 16. One home for `verify/` [done]

Problem. `verify/` exists here (28 files, with `sandbox.py`, shims and benches) and as an older 18 file copy in
the ecc-research repo (no sandbox). `platform/core.py` is byte identical in both. No file says which copy is
the real one, and `docs/PUBLISH_READINESS.md` in ecc-research names this repo as the product.

Change. Treat this repo as the home of `verify/`, `platform/` and `web/`. In ecc-research replace `verify/`
with a one line README pointing here, after checking nothing there imports it (the journal has its own
`journal/sandbox.py`, `checks.py`, `guard.py`, `ledger.py`). Add one line to both READMEs saying where each
component lives. Agents may not edit ecc-research `DECISIONS.md` (its AGENTS.md rule 2), so the planner
proposes the choice as an issue comment there and the owner or the architect logs it. Either direction is
fine; there is one copy afterwards.

Accept. `grep -r "verify" --include=*.py` in ecc-research shows no import of the removed folder, and its
tests pass.

## 17. External timestamp for the ledger head [done: script and dry-run only; real stamp still needs an owner yes]

Idea. A hash chain proves order, not that the whole chain was not rewritten later. Stamping the weekly head
hash with OpenTimestamps (`ots stamp`, later `ots upgrade`, commit the `.ots` file) proves the head existed
before a Bitcoin block, at no cost. It sends one hash to public calendar servers, which is an outside network
action, so it needs a logged owner yes under the rules above. Until then, the weekly hash already written to
ecc-research `DECISIONS.md` is the anchor. Prepare the script and a dry run test only.

---

## Checked and left out because they already exist or are already planned

Delimiters for paper text in prompts (named gap, rule 4; item 13 ports the journal's scan, the delimiters
stay as planned there). Skipping finished sections on rerun (named gap, rule 2). The "proved" fidelity note in the
web UI (named gap, rule 5). The extracted `headline_n` and `headline_p` grounding (named gap, rule 4). Every
screener point in ecc-research `docs/REVIEW_2026-11-11.md`: level inflation, the anti predictive citation
feature, multiple comparisons, month level dates, missing prestige on cards, memorisation subset size, full
text leakage. Screener recalibration, same family failover, parallel referees, the quota guard and the
prestige join (review action table, `journal/PLAN_NEXT.md`). Journal ledger tamper, truncation, reorder and
pre resolution scoring (`journal/tests/test_ledger.py`). The collusion audit with synthetic colluders
(`PLAN.md` section 6, Phase 2). Zip bomb, traversal, symlink, fork bomb, memory and network containment
(`web/tests/test_e2e.py`). No AUROC above 0.85 was found.

## What was not verified

- Whether the demo's 492 matched numbers include files the rerun never rewrote (item 4).
- Lean behaviour for `sorryAx` and `#eval` (item 3) and the environment leak under real bwrap (item 2).
- `web/ui.py`, `web/app.py` and the ecc-research folders `grading/`, `matching/`, `analysis/`, `retro/` were
  read by outline, tests and the 11 Nov review, not line by line.
