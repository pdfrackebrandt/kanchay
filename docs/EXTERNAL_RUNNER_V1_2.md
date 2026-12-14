# External runner amendment v1.2 (pre-registered 13 Nov 2026, Europe/London)

Dated amendment to the official code-check *runner*, frozen and hashed
before any rescore of the 72 labeled external packages and before any
v4 mutation score that uses the detector changes below. Labels and the
v1.1 package universe are unchanged. Native Stata remains not-runnable
inside `plan()`, as the owner decided earlier. This file is the rule.

## A. Widened R and Python entry points

`plan()` still prefers, in this order, an existing exact match:

1. `run_all.sh` at the package root (plus the existing `get_inputs.sh` /
   `local_env.sh` handling).
2. `reproduce.sh` anywhere.
3. Exact classic names, case-sensitively as today: `run_all.R`,
   `master.R`, `main.R`, `run.R`, `Master.R`, `00_master.R`, and the
   Python and Julia analogues already listed.
4. A `Makefile` / `makefile` / `GNUmakefile` at the root, or the only
   Makefile if the root has none.
5. Jupyter notebooks, as today.

If none of those fire, the runner may now also accept, still
deterministically:

6. **Stem names** (case-insensitive, any directory): a file whose stem
   is `run_all`, `master`, `main`, `run`, `run_me`, `replicate`,
   `replication`, `replication_code`, `replication_script`, `reproduce`,
   `00_master`, `00_run`, or `00_main`, with suffix `.R`, `.r`, or
   `.py`. Names whose stem is only `helper`, `utils`, `functions`,
   `setup`, or `config` are not entries.
7. **README-declared order.** A README (`.txt`, `.md`, `.rst`, or a
   README PDF that `pdftotext` can read) that names existing R or
   Python scripts as the way to reproduce results, or that contains
   `Rscript` / `R CMD BATCH` / `python` commands pointing at such
   files. Those scripts are run in the order they are named. A file
   the README only describes as a helper, utility, or library is
   skipped.
8. **A clearly named main analysis script** such as `an_main.R`,
   `*_maintext.R`, `*_main.py`, or a `*ReplicationScript*` file, when
   it exists and is not a helper.
9. **Numbered scripts.** If a single code directory contains two or
   more R or Python files whose names start with a leading number or
   with `A_`/`B_`/`C_` style prefixes, they are run in lexicographic
   order, excluding helpers.
10. **Single analysis script.** If, after excluding helpers, there is
    exactly one `.R` or `.py` analysis file, that file is the entry.
11. **R Markdown.** If there is still no `.R`/`.py` entry and there is
    an `analyze.Rmd`, `main.Rmd`, `run.Rmd`, or `master.Rmd` (or a
    single non-helper `.Rmd`), it is knitted with `rmarkdown::render`
    when that package is already present or is installable from CRAN.

Stata `.do` files are never an entry. A `.txt` file that the README
identifies as a Stata do-file, or whose contents are clearly a do-file,
is treated as Stata, not as an R/Python entry.

### Working directory

The working directory is the package root when (a) a README tells the
reader to run from the parent, project, or root directory, or (b) the
entry lives in a subdirectory and is invoked in the README with a path
from the root (for example `Rscript scripts/run.R`), or (c) the entry
is in a subdirectory and the package root has a `data/` (or `Data/`)
directory that the script refers to by that name. Otherwise the working
directory is the directory that contains the entry script (unchanged).

### Missing packages (CRAN / PyPI only)

Before the sandboxed run, a setup step with network, and with no
account, may install missing R packages from CRAN and Python packages
from PyPI into a box-local library that is then bind-mounted into the
sandbox. Only packages named by `library` / `require` / `import` /
`from X import` in the scripts to be run, or listed in `renv.lock`,
`requirements.txt`, or `DESCRIPTION`, are installed. GitHub remotes,
private indexes, and anything that needs a login are not installed; if
a required package is only available that way, the run is recorded as
failed for a missing package, not as a detection. `renv::restore()` is
used only against CRAN sources.

### Stata-primary packages stay natively not-runnable

If a recognised R or Python entry exists that the README or the file
name identifies as reproducing paper results (not merely a power
calculation, helper, or utility), that entry is run even if `.do` files
are also present. The `.do` files themselves are not run.

A package is **Stata-only** (native not-runnable) when every analysis
script that the README — or, if there is no README, the obvious main
script names — identifies as producing the paper's results is a Stata
do-file, or when the only scripts are do-files. Stata-only counts are
reported separately. Native `plan()` does not run Stata.


### Implementation notes (same date)

- When the working directory is the package root and the entry lives in a
  subdirectory, the command invokes the script by its path from the root
  (for example `Rscript scripts/run_hbg_replication.R`), not by basename
  alone.
- If the README contains `Rscript` / `R CMD BATCH` / `python` commands,
  only those invoked scripts are run, in the order named, not every script
  filename mentioned later (for example files the master script `source()`s).
- A `setwd()` or `os.chdir()` to a path that does not exist is ignored,
  so an author-machine working directory does not move the process off the
  staged package. A `setwd` to a directory that does exist is honoured.

- CRAN installs use a public CRAN binary mirror (Posit Package Manager)
  with the required R user-agent, falling back to cloud.r-project.org
  source, so packages that would otherwise need cmake or a compiler can
  still be installed without a login when a Linux binary exists. Source
  installs use the box toolchain (`make` and the conda compilers) when
  it is present. An install is recorded as failed if the package is not
  actually present afterwards (`install.packages` can exit 0 on failure).

## B. Stata translation path (same amendment)

After the native entry-point decision, Stata-only and Stata-plus-other
packages in the labeled set of 72 may be *translated* to Python or R
and run through the official code check. Native Stata is still
not-runnable. Every result from a translated package is labelled
`run_kind: "translated"` and is reported separately from native runs.

### Rules

- Translator: Pantera only, free models, anonymous prompts (`llm.blind`,
  no paper title, author, DOI, or repository name in the prompt). One
  long-context slot, through the shared limiter, so the maths job is
  not displaced.
- Input: the package's do-files (and a do-file saved as `.txt`), plus
  the list of data-file names present in the package. No author
  identity. Paths in the prompt are replaced by `<path>` via `blind`.
- Output: a single self-contained Python (pandas / numpy / statsmodels)
  or R script, written into a working copy as `main.py` or `main.R`.
  The original `.do` files are left in place but are not the entry.
- The official `plan()` / `code_check` then runs that working copy
  under the v1.2 native rules (working directory, CRAN/PyPI install,
  sandbox). Translation is a wrapper around the official check, not a
  change to the native Stata-not-runnable rule.

### Pass criterion

A translated package is **reproduced** when the translated script exits
0 and either:

- shipped numeric outputs exist and the official number-differ
  (rtol `1e-6`) reports zero mismatches, or
- no shipped numeric outputs exist, the script writes numeric output,
  and the official `paper_match` finds those regenerated decimals in
  the paper (or, if the article PDF is not in the cache, the citing
  I4R report already used as `paper.txt`) at their printed precision,
  with `found == of` and `of >= 1`.

Otherwise the package is **not reproduced** on the translation path.
Information-only hygiene notes do not fail it. Metamorphic and
known-truth checks still run when the official number-differ passes;
any flag they raise is reported, but the translation-path *primary*
pass/fail is the criterion above.

### Cap (this wave)

- At most the labeled Stata-primary packages in the 72, and at most 12
  translations in manifest id order.
- One translation attempt per package, plus at most one syntax-only
  retry if the first script does not parse (`ast.parse` or `parse()`).
- Combined do-file source is capped at 100,000 characters; longer
  input is truncated and noted. A package whose do-files exceed this
  after truncation to empty is skipped, not translated.
- One concurrent long-context Pantera call. Wall cap per call: 20
  minutes. If Pantera is unreachable or the slot times out, the
  package is `translation_skipped`, not a detection and not a
  false alarm.

## C. Scoring and reporting

The 72 labeled packages are rescored only after this file and the
implementation are committed and hashed. Report, with 95% Wilson
intervals where the denominator is positive:

- Native runnable count; native detection rate; native false-alarm
  rate; native Stata-only count; other native not-runnable reasons.
- Translated attempted / runnable / skipped counts; translated
  reproduction rate (pass criterion above); translated detection and
  false-alarm rates under the official flag rule, all among
  translated-runnable packages, and all separate from the native
  rates.

An empty denominator is reported as undefined, not as 0%.

## D. Detector changes in the same commit (mutation v4)

These are also frozen before any v4 score, and before the external
rescore that uses the same `code_check`:

- `y_shift`: when the script demeans, ranks, or within-transforms `y`,
  a uniform location shift of `y` is expected to leave every printed
  number unchanged (including a printed intercept of zero). That is a
  pass. Unexpected number changes are still a violation. First
  differences and growth rates of `y` still skip the check.
- A new static check, `wrong_index_diff`, flags a first difference of
  `y` taken after sorting by the regressor `x` without a panel
  `groupby`. That is the `first_diff_by_x` fault. It is not caught by
  `y_shift` or `known_truth`, because a location shift of `y` is still
  cancelled by any first difference, and the unstandardized slope of
  `Δy` on `Δx` still moves by the planted `δ`.

A new held-out catalog v4, with new seeds and the same plus this
mutator as templates, is generated, hashed, and committed before it
is scored.
