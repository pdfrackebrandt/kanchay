# External package set v3 (pre-registered 13 Nov 2026, Europe/London)

Dated amendment. The v2 rule in `docs/EXTERNAL_V2.md` did not reach its
target of 60 official packages and was not frozen or scored. This
amendment names new sources and the inclusion rule *before* any v3
harvest or official `code_check`. The cheap file-type census, the label
ontology, and the already-frozen v1.2 native scorer are unchanged.
Native Stata remains not-runnable. This file is the rule. Manifest,
labels, and the cheap-runnability census are frozen and hashed, after
review, before any official `code_check` run.

## A. Purpose

Official v3 rates are computed only on packages that:

1. can be downloaded without an account or login, from a public
   Dataverse, Zenodo, OSF, GitHub, GitLab, Figshare, or public openICPSR
   file, and
2. have at least one R or Python analysis file under the cheap
   file-type census in §B (the same suffixes as v2), and
3. have a verbatim, sourced label of `error_present` or
   `clean_reproduced`.

The target is at least 60 such packages, as balanced as the sources
allow (see §E). If more than 60 qualify, the official set may grow to
at most 80 under the same balance cap. An empty denominator is
reported as undefined, not 0%.

## B. Cheap runnability screen (no execution)

The v2 screen is reused without change, including the existing
streaming fetch and size caps:

- Download, or resume a download, of the public payload. HTTP 401/403,
  a login or SSO page, or a landing page without a file is recorded as
  `login_wall` or `no_url` and the package is out of the official set.
  No account is created or used. A payload that exceeds the fetch size
  cap is recorded as `too_large` and is out of the official set.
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

Every official label has a verbatim quote and a source. No wording is
invented. Verdicts are the same as v2:

- `error_present`: the source says a coding error (or equivalent) was
  found in the analysis code *that is in the package under test*. The
  quote must support that.
- `clean_reproduced`: the source says the results were computationally
  reproduced and does not report a coding error that undermines them.
  Brodeur-style wording such as "we do not find any coding errors that
  undermine the authors' analysis or conclusions" is acceptable, and
  must be quoted.
- Ambiguous reports are left unlabeled and are out of the official
  set. `transcription_only` may be recorded but does not count toward
  the 60.

Title tags, traffic-light icons, and catalog metadata are discovery
hints only. They are not themselves a label.

Existing v1 or v2 labels that already have a quote and source may be
reused for the same package when that package also passes §B. A later
source does not overwrite an earlier quoted label for the same
payload.

## D. Universe and sources

The sources below were checked for public, no-login access before this
rule was written. Only the sources in §D.1–D.3 are harvested under
this amendment. §D.4 records sources that were considered and are
*not* used.

### D.1 Carry-forward from v2

Packages that already satisfied the v2 inclusion rule (open download,
§B census pass, and a §C label) remain in the v3 universe. They keep
their existing ids and labels. They are not re-fetched unless the
cached payload is missing. Duplicates of a new harvest are dropped:
first by id, then by payload sha256, then by canonical package URL.

### D.2 Further I4R discussion papers

The Institute for Replication discussion-paper series is public
(EconPapers, IDEAS, and the institute site). v2 used a curated
subset of that series. v3 systematically considers every public
discussion paper in the series that is not already represented in the
v2 universe, in discussion-paper number order, including papers whose
full text was not in the local report cache and is fetched from the
public series page.

A paper enters the candidate pool only when:

- the report text contains a verbatim sentence that supports
  `error_present` or `clean_reproduced` under §C, and
- an open, no-login package URL is present in the report (or already
  recorded for that paper), and
- the payload passes §B.

Meta-papers, methods papers, and generic remarks about coding errors
in the literature (not in a named package under test) stay unlabeled.
Ids are `i4r_dp_NNN` as in v2.

### D.3 ReScience C

ReScience C is a public, open-access journal of computational
replications. Its catalog, article PDFs (Zenodo), and linked code
(GitHub or Zenodo) are downloadable without an account.

Include an article only when all of the following hold:

- the catalog type is a replication (editorials and untyped notes are
  out),
- the catalog language includes R or Python,
- a public code URL is present,
- the article text contains a verbatim §C quote, and
- the linked payload passes §B.

The package under test is the publicly linked ReScience code, not an
unrecovered original-author archive, unless that archive is itself the
linked payload.

- `clean_reproduced` requires a quoted sentence in the article stating
  that the original results were computationally reproduced (in full,
  or the main reported results).
- `error_present` requires a quoted sentence stating a coding error
  (or equivalent) *in the code that is in the downloaded package*. A
  report that the original paper could not be replicated, without
  identifying an error in the downloaded code, is unlabeled and is out
  of the official set.

Ids are `rescience_c_V_I_P`, where V, I, and P are the catalog volume,
issue, and article number, zero-padded (for example `rescience_c_09_02_18`).

### D.4 Sources considered and not used under this amendment

- **Replication Wiki** (replication.uni-goettingen.de). A real, public
  wiki of replication studies. At the time this amendment was written
  (13 Nov 2026, evening, Europe/London) the site served a maintenance
  page and the MediaWiki API returned HTTP 500. It is not harvested
  here. A later dated amendment may add it if the site is reachable
  without an account.
- **Social Science Reproduction Platform (SSRP).** The project and its
  homepage are public. At amendment time the reproductions catalog,
  search, and metrics routes returned HTTP 404 without an account. No
  account will be created. Not harvested.
- **AEA and similar journal data-editor annual reports.** These
  reports are public but aggregate. Per-package pre-publication
  reports, and the default AEA openICPSR archive, often require login.
  They are not a systematic harvest source. A package may still enter
  if a *public* per-package report with a verbatim §C verdict and a
  no-login open URL is already in hand (the v2 §C route).
- **Script-execution audits**, including Trisovic, Somers, Couture, and
  Crosas, "A large-scale study on research code quality and execution",
  *Scientific Data* 9, 60 (2022), and its Harvard Dataverse deposit.
  That study measures whether R files execute, and states that
  successful execution does not mean the reported results were
  produced. Execution success or failure is not a §C label.

### D.5 Fetch order and convention

Harvest in this order: carry-forward cache, remaining I4R discussion
papers in number order, then ReScience C catalog entries in volume,
issue, and article-number order. Fetch is resumable, no login, same
user-agent convention as v1/v2, streaming to disk with the existing
size caps. Rejected candidates (login, no URL, too large, census fail,
unlabeled) are kept in the census file, not dropped silently.

## E. Official-set rule (deterministic)

Among packages that pass §B and have a §C label of `error_present` or
`clean_reproduced`, take candidates in lexicographic id order, with
this balance cap:

- Target at least 60 official packages, and at most 80.
- Take a candidate unless doing so would make one arm more than 10
  larger than the other *and* the smaller arm has fewer than 25
  packages still available later in the queue. Equivalently: fill both
  arms in id order; once one arm is 10 ahead of the other, skip
  further packages of the leading arm until the trailing arm catches
  up, or until the trailing arm is exhausted.
- Stop when 80 official packages have been taken, or when the
  candidate list is exhausted, whichever comes first.
- If, after the universe is exhausted, fewer than 60 official packages
  qualify, do not freeze the official set and do not run the official
  scorer. Record the shortfall and the arm counts in a dated note.
  Do not pad with unlabeled packages. Do not lower the target in this
  file.

## F. Scorer (official run, after freeze)

Only after this amendment, the v3 manifest, the v3 labels, and the
census have been committed and hashed, and only on the official set:

- Run the official `code_check` under the already-frozen v1.2 native
  runner (entry points, working directory, CRAN/PyPI install, sandbox).
  The runner itself is not modified by this amendment.
- Use the same official flag rule as v1.2. Information-only hygiene
  notes are not flags.
- The Stata translation path is *not* part of official v3 rates.
  Native Stata remains not-runnable.
- Report, with 95% Wilson intervals where the denominator is positive:
  official n; runnable count; detection rate among runnable
  `error_present`; false-alarm rate among runnable `clean_reproduced`;
  not-runnable reasons. Empty denominators are undefined, not 0%.

## G. Review and freeze

A blinded Elephant-Goldfish review of this rule (restate, two hostile
reviews, go/no-go) is recorded before the official set is hashed.
Implementation of the screen and the fetch may start under this rule
once it is committed, but `code_check` may not. After a GO, and only
if the official set meets the §E target, the manifest, labels, and
census are hashed and committed, then the official run may start.
