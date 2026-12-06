# code-v4infra3 (dev only until frozen; owner decision 23 Nov 13:06 GMT)

Separately disclosed third infra round. Launch on held-out only after v4i2 held-out finishes, after dev validation,
EG review, protocol addendum and freeze. Classes chosen from error classes in the v4i2 logs (disclosed), never from
whether a package's numbers matched.

- X1 author-machine executable paths (built, commit 10dd5483a): absolute tool path that does not exist here
  (e.g. options(tikzLatex = "/Library/TeX/texbin/pdflatex"), /usr/local/bin/python3) -> same base name on PATH.
  R: system/system2/options(tool-like keys); Python: subprocess.Popen/os.system. Seen: tikzDevice figure scripts
  ("getMetricsFromLatex ... error in running command"); the box's pdflatex works in the sandbox, the hard-coded
  macOS path was the cause, so no extra font package is needed for this case.
- X2 deposit-date library versions for packages that do not pin versions (no requirements pins, renv.lock,
  install_version): Python via uv venv with --exclude-newer <deposit date> and the newest CPython minor released
  before that date (uv-managed, conda-free); R via a Posit Package Manager CRAN snapshot at the deposit date into a
  per-date library. Seen: pandas numeric_only / OpenpyxlWriter.book, numpy ragged-array, ggplot2 'Stat' not found,
  tibble/dplyr aborts. Rule (fixed before dev): default env first; if any script fails and the package is unpinned,
  the whole package is rerun once in the deposit-date env and that rerun is the official v4i3 result (both kept).
- X3 runtime repository calls in an offline sandbox: update.packages()/install.packages() with no mirror set ->
  options(repos) set to the local CRAN cache and update.packages a no-op (packages are pre-installed).
- X4 README-documented invocations with arguments (e.g. R CMD BATCH '--args 16 5 0 0' script.R): when the README
  lists explicit command lines for a script, run those lines instead of the bare script. Candidate; decide on dev.
- LaTeX fonts: keep E9 packages; add mktextfm-on-demand only if a dev package shows a missing .tfm.
Dev validation: positive control 21419250 must not regress; X1/X3 synthetic fixtures; X2 on dev packages that fail
with API drift; negative control unchanged.
