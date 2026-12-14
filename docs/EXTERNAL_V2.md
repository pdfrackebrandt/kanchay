# External package set v2 (pre-registered 13 Nov 2026, Europe/London)

Dated amendment. The v1 / v1.2 labeled set of 72 cannot show whether
the official checker works on real packages: 46 of those 72 fail before
a run starts (login wall 29, no URL 17), and 12 are Stata-primary.
This amendment selects a new official set of *openly downloadable*
R or Python replication packages with a cited, independent outcome
label. Native Stata remains not-runnable. The v1.2 runner and the
translation path are unchanged. This file is the rule. Manifest,
labels, and the cheap-runnability census are frozen and hashed, after
review, before any official `code_check` run.

## A. Purpose

Official v2 rates are computed only on packages that:

1. can be downloaded without an account or login, from a public
   Dataverse, Zenodo, OSF, GitHub, or public openICPSR file, and
2. have at least one R or Python analysis file under the cheap
   file-type census below, and
3. have a verbatim, sourced label of `error_present` or
   `clean_reproduced`.

The target is at least 60 such packages, as balanced as the sources
allow (see §E). An empty denominator is reported as undefined, not 0%.

## B. Cheap runnability screen (no execution)

Before a package is frozen into the official set, and *only* in this
form, a package may be fetched and inspected:

- Download, or resume a download, of the public payload. HTTP 401/403,
  a login or SSO page, or a landing page without a file is recorded as
  `login_wall` or `no_url` and the package is out of the official set.
  No account is created or used.
- A *file-type census*: list the payload (zip or tar members, or a
  directory walk). Count suffixes. The package *passes* the census if
  at least one member has suffix `.R`, `.r`, `.Rmd`, `.rmd`, `.py`, or
  `.ipynb`. Stata-only (`.do` / `.ado` and no R/Python) and MATLAB-only
  (`.m` and no R/Python) packages fail the census and are out of the
  official set. A mixed package (Stata plus R or Python) *passes*; the
  already-frozen v1.2 native planner then decides whether an R/Python
  entry exists.
- Record, for every fetched package: id, URL used, HTTP status, bytes,
  sha256, suffix counts, pass/fail, and the reason if it fails.
- Do not run scripts, install packages, or call `code_check` during
  the screen. Shipped numeric outputs are not compared at this step.

This screen estimates "can this package even be opened as R or Python
source?", not "does it reproduce". A later official run may still be
not-runnable (no recognised entry, missing data, a failed install).

## C. Labels

Every official label has a verbatim quote and a source. Allowed
sources, already public:

- Brodeur et al. (2026) *Nature* supplementary "List of Articles and
  Reproduction", and the I4R report it cites.
- Other I4R discussion-paper reports.
- Journal data-editor or replication reports (AEA, REStud, *Economic
  Journal*, and similar reports that are already public).
- A published comment, erratum, or corrigendum that names a coding
  error in the analysis code, or that reports a clean computational
  reproduction.

Verdicts:

- `error_present`: the source says a coding error (or equivalent) was
  found in the analysis code. The quote must support that.
- `clean_reproduced`: the source says the results were computationally
  reproduced and does not report a coding error that undermines them.
  Brodeur-style wording such as "we do not find any coding errors that
  undermine the authors' analysis or conclusions" is acceptable, and
  must be quoted.
- Ambiguous reports are left unlabeled and are out of the official
  set. `transcription_only` may be recorded but does not count toward
  the 60.

Existing v1 labels that already have a quote and source may be reused
for the same package id when that package also passes §B. No new
wording is invented.

## D. Universe and fetch order

Start from the frozen v1 manifest (189 packages). For a package whose
author URL was a login wall or missing, a *public* alternative already
recorded on the manifest (replicator OSF, GitHub, Zenodo, or Dataverse
URL) may be tried, once, in that order. openICPSR landing pages that
already failed as `login_required` are not retried unless a distinct
public file URL is already recorded.

Additional public I4R discussion papers may be added, with ids
`i4r_dp_NNN`, when both the report and an open package URL are public
and the package is not already in the v1 manifest. They are appended
in DP-number order.

Fetch is resumable, no login, same user-agent convention as v1.

## E. Official-set rule (deterministic)

Among packages that pass §B and have a §C label of `error_present` or
`clean_reproduced`, take candidates in lexicographic id order, with
this balance cap:

- Target at least 60 official packages.
- Take a candidate unless doing so would make one arm more than 10
  larger than the other *and* the smaller arm has fewer than 25
  packages still available later in the queue. Equivalently: fill both
  arms in id order; once one arm is 10 ahead of the other, skip
  further packages of the leading arm until the trailing arm catches
  up, or until the trailing arm is exhausted.
- If, after the universe is exhausted, fewer than 60 official packages
  qualify, freeze the qualifying set, report the shortfall and the
  arm counts, and do not run the official scorer until a dated
  amendment changes the target. Do not pad with unlabeled packages.

Rejected candidates (login, no URL, census fail, unlabeled) are kept
in the census file, not dropped silently.

## F. Scorer (official run, after freeze)

Only after this amendment, the v2 manifest, the v2 labels, and the
census have been committed and hashed, and only on the official set:

- Run the official `code_check` under the already-frozen v1.2 native
  runner (entry points, working directory, CRAN/PyPI install, sandbox).
- Use the same official flag rule as v1.2. Information-only hygiene
  notes are not flags.
- The Stata translation path is *not* part of official v2 rates.
  Native Stata remains not-runnable.
- Report, with 95% Wilson intervals where the denominator is positive:
  official n; runnable count; detection rate among runnable
  `error_present`; false-alarm rate among runnable `clean_reproduced`;
  not-runnable reasons. Empty denominators are undefined, not 0%.

## G. Review and freeze

A blinded Elephant-Goldfish review of this rule (restate, two hostile
reviews, go/no-go) is recorded before the official set is hashed.
Implementation of the screen and the fetch may start under this rule
once it is committed, but `code_check` may not. After a GO, the
manifest, labels, and census are hashed and committed, then the
official run may start.
