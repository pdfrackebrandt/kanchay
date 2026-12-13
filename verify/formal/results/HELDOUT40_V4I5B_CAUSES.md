# Held-out 40 after v4i5b: what still blocks each paper (13 Dec 2026)

Read from run logs for failure categories only (code_check.json run tails, install logs, shipped-file checks). Nothing here changes any label. The 40 packages are now seen data: fixes for the causes below must be built and validated on development packages, and scored on a fresh frozen batch.

Classes: **engineering** = general runtime work (version pins by deposit date, GitHub/archive resolution, system libraries, path and directory shims); **compute** = needs more time, memory or cores; **comparator** = the code ran, but the checker has little or nothing to compare against (no shipped outputs, paper tables not parsed); **unsolvable without data** = the package does not ship what the scripts read.

| outcome | engineering | compute | comparator / hand check | unsolvable without data | needs inspection |
|---|---|---|---|---|---|
| could-not-run | 12 | 8 | 0 | 3 | 0 |
| failed | 0 | 1 | 0 | 0 | 2 |
| partial | 1 | 0 | 13 | 0 | 0 |

No remaining could-not-run paper is Stata-only, MATLAB-only or blocked by a stated restricted-data notice (all 23 have stata_only false and no restricted-data mention).

| batch | id | frozen | v4i5b | root cause | solvable by | note |
|---|---|---|---|---|---|---|
| b3 | 10601297 | could-not-run | failed | compute | compute | Python run hit the time limit; the partial outputs it did write match only 50% |
| b3 | 10724847 | could-not-run | could-not-run | compute | compute | OOM kill (rc 137) at 12 GB and a GitHub-only package (FRD) missing; scripts also download data at run time |
| b3 | 10871241 | could-not-run | could-not-run | R runtime | engineering | archived CRAN packages (dummies, lettercase) not installed; parallel (PSOCK) workers die in the sandbox |
| b3 | 10957107 | could-not-run | could-not-run | compute | compute | forked parallel worker killed (OOM) after 6,500 s |
| b3 | 12637091 | could-not-run | could-not-run | R runtime | engineering | ggplot2 too new for the author code (panelView/theme error); GitHub-only package ripw missing |
| b3 | 12674972 | could-not-run | could-not-run | Python runtime | engineering | sklearn too new (loguniform import); needs deposit-date library pins |
| b3 | 12789158 | could-not-run | could-not-run | R runtime | engineering | GitHub-only package aciccomp2016 not resolved |
| b3 | 12811612 | failed | failed | comparator / randomness | needs inspection | ran cleanly (2 scripts) but 52% of numbers match: possibly seeds / ordering / tolerance, possibly real differences |
| b3 | 13323460 | could-not-run | could-not-run | compute | compute | 27 R scripts, last one hit the time limit after about 13 h wall |
| b3 | 13350919 | could-not-run | could-not-run | Python runtime | engineering | JAX traceback on a contracting example; cause not diagnosed (probably library version) |
| b3 | 14009344 | partial | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b3 | 14040733 | could-not-run | could-not-run | compute | compute | R script hit the time limit; RSGHB failed to install |
| b3 | 14946864 | could-not-run | could-not-run | compute | compute | single R script hit the 2 h limit (about 7.8 h wall incl. retries) |
| b3 | 15042114 | partial | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b3 | 15171317 | could-not-run | could-not-run | compute | compute | R script hit the time limit (about 13 h wall); parallel workers also die |
| b3 | 15597345 | could-not-run | could-not-run | data not shipped | unsolvable without data | script reads sample_data.csv which is not in the package |
| b3 | 15851727 | partial | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b3 | 16963156 | could-not-run | could-not-run | Python runtime | engineering | pandas too new (categorical groupby error); quantum-solver package dwave not installable (may need an account for that step) |
| b3 | 18967487 | could-not-run | could-not-run | R runtime | engineering | CRAN-archived package hdi not installed for this R |
| b3 | 8423395 | could-not-run | could-not-run | Python runtime | engineering | pyreadr missing from the per-package Python environment |
| b4 | 13742789 | could-not-run | could-not-run | R runtime | engineering | sys.frame ofile edge case still not handled (Z4 gap), 2 scripts also OOM-killed; GitHub-only packages unresolved |
| b4 | 15349753 | could-not-run | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b4 | 15698351 | partial | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b4 | 18420142 | could-not-run | could-not-run | data not shipped | unsolvable without data | script reads Data/IVR_Data.dta which is not in the package |
| b4 | 19670063 | partial | partial | compared to shipped outputs, not full | comparator | 96-98% of numbers match; the rest need triage (tolerance, formatting, version drift) and a blind hand check |
| b4 | 20079094 | could-not-run | could-not-run | R runtime | engineering | ggsave to a folder that does not exist (newer ggplot2 errors); needs create-dir shim or ggplot2 date pin |
| b4 | 20079600 | failed | failed | comparator / randomness | needs inspection | ran cleanly but numbers do not line up with the shipped outputs (mismatches outnumber compared) |
| b4 | 21486584 | partial | partial | compared to shipped outputs, not full | comparator | 96-98% of numbers match; the rest need triage (tolerance, formatting, version drift) and a blind hand check |
| b4 | 8095574 | partial | partial | compared to shipped outputs, not full | engineering | 198/198 shipped numbers match, but 11 of 13 scripts failed so most of the package was not exercised |
| b4 | 8170048 | partial | partial | ran, nothing to compare against | comparator | ships no outputs; paper-cell lookup found 213 of 317 published cells in the regenerated output (chance 34%) but this is not part of the label |
| b4 | 8170197 | could-not-run | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b4 | 8372384 | could-not-run | could-not-run | R runtime | engineering | old stargazer breaks on current R ("condition has length > 1"); genderizeR missing |
| b5 | 16270303 | could-not-run | could-not-run | data not shipped | unsolvable without data | pipeline needs intermediate .RDS results from an earlier simulation stage that are not shipped |
| b5 | 16761115 | could-not-run | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b5 | 16924797 | could-not-run | could-not-run | R runtime | engineering | Java library (libjvm) missing for xlsx/rJava; Rmd render stops |
| b5 | 17490923 | partial | partial | ran, nothing to compare against | comparator | ships no outputs; 11 of 35 published cells found (chance 2%), not part of the label |
| b5 | 18348137 | partial | partial | ran, nothing to compare against | comparator | package ships no output files; paper text not available to the checker (or no decimals found) |
| b5 | 18890696 | could-not-run | could-not-run | compute | compute | 61 R scripts, several time out; author-side bug (object vES.ind not found) and MQX package missing |
| b5 | 22643167 | could-not-run | could-not-run | compute | compute | single R script hit the 2 h limit |
| b5 | 24358451 | partial | partial | compared to shipped outputs, not full | hand check | 2239/2239 match after ignoring 4 volatile run-time values (Z11), so it counts partial until a blind hand check |
