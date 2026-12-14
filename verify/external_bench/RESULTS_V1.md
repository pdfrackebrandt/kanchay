# Official external-set scores (labels v1.1)

Recorded 13 Nov 2026, 17:22 Europe/London (GMT), on the v1.1-amended
manifest SHA-256
`e9993a59c4466df34d58455a179c19d0fcd3aa393992b143ee0ae57218d73233`
and labels SHA-256
`04d0608bfbe8a0d3ae120184ecf271c345a9120cccb2e519390e27baccb4c231`.
Both files were committed (`ece889c`) before this score. Headline
rates use 95% Wilson intervals where n > 0.

Labeled set: 35 `error_present`, 36 `clean_reproduced`, 1
`transcription_only`. All 72 labeled packages were scored. None was
officially runnable under the pre-registered entry rule.

## Primary rates

| Metric | n | Rate | 95% Wilson CI |
|---|---|---|---|
| Detection (flagged / runnable `error_present`) | 0/0 | undefined | — |
| False alarms (flagged / runnable `clean_reproduced`) | 0/0 | undefined | — |

No primary rate is reported for an empty runnable denominator. This is
not a 0% detection rate and not a 0% false-alarm rate.

`transcription_only` (1 package) is excluded from the detection rate, as
pre-registered, and was also not-runnable.

## Not-runnable breakdown (all 72 labeled packages)

| Reason | n |
|---|---|
| Login wall (typically openICPSR or a journal supplement) | 29 |
| No public package URL in the manifest | 17 |
| Code present, but no recognised entry point (`run_all.sh`, `reproduce.sh`, Makefile, master/main `.R`/`.py`/`.jl`, notebooks) | 13 |
| Stata-only (Stata is proprietary and is not on the sandbox) | 8 |
| Main script is Stata; other language present but has no recognised entry point | 4 |
| Zip expands beyond the official size limit | 1 |
| **Total** | **72** |

A login wall, a missing URL, a Stata/MATLAB-only package, or a missing
recognised entry point is out of scope for the primary rates. These are
not detections and not false alarms.

Several downloaded packages do contain R or Python scripts under other
names (`analysis.R`, R Markdown, and similar). The official `code_check`
entry rule does not treat those as runnable. That limitation is
documented here rather than relaxed after looking at the scores.

## Notes

- Payloads stay in the box-local cache with SHA-256 in `FETCH_INDEX.json`.
  Nothing whose licence forbids redistribution was committed.
- Public Dataverse, Zenodo, and OSF deposits were fetched with no account.
- The flag rule, had any package been runnable, is the mutation-bench
  product signal (top tier withheld for a non-information reason, or
  `known_truth` not-recovered).
