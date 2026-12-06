# b3 could-not-run diagnosis (diagnostic only; written 23 Nov 2026 ~19:20 GMT from b3 logs)
b3's headline stays frozen v4i3. This note only selects candidate generic classes for a possible v4i5, which would be built and validated on dev only and applied to a new batch. 15 of the 19 scored b3 packages are could-not-run. Main error per package (first failing script):

| id | first blocking error | class | generic fix? |
|---|---|---|---|
| 16963156 | pandas: cannot save into a non-existent directory | missing output dir | yes, already in v4i4 (Y1) |
| 13350919 | `import contracting` (package's own module, run from subfolder) | package-local Python module | yes, already in v4i4 (Y5) |
| 12637091 | ggsave into missing dir; package-local R package `ripw`; then `../data/simul_aipw.RData` missing (written by a script that failed earlier) | dir + bundled pkg + order | mostly v4i4 (Y1, Y2); remainder unknown until rerun |
| 12674972 | README placeholder `[cores]`; then `sklearn.utils.fixes.loguniform` removed (requirements.txt present, but the shared newer scikit-learn was used) | placeholder + API drift despite pins | Y6 in v4i4; pins not isolating the shared lib = v4i5 candidate (per-package venv when pins exist) |
| 8423395 | `pyreadr` not built in deposit-date venv: `bzlib.h` missing | system build headers | v4i5 candidate (box -dev headers, or prefer binary wheels) |
| 10601297 | `rpy2` missing (Python-R bridge) | missing bridge package | v4i5 candidate (install rpy2 against the box R) |
| 10724847 | `RDHonest`, `optrdd` not installed (GitHub-only); `download_all_packages.R` failed with no CRAN mirror | GitHub-only R packages | partly Y4 (mirror); GitHub install = v4i5 candidate (parse owner/repo from any install_github/remotes/pak call incl. vectors) |
| 12789158 | `aciccomp2016` not installed (GitHub-only) | GitHub-only R package | v4i5 candidate (same) |
| 15171317 | `CVXR` not installed (library(pkg) in a loop; source build failed) | R package with system deps | v4i5 candidate (system libs / binary builds) |
| 18967487 | `hdi` not installed although install_version is used | archived-CRAN install failure | v4i5 candidate (CRAN Archive / dated snapshot fallback for install_version) |
| 10871241 | parallel SOCK workers die (`unserialize ... error reading from connection`) | parallel workers in sandbox | v4i5 candidate, needs dev diagnosis (per-worker rlimits / core count); results must stay seed-identical |
| 10957107 | forked `future` workers die (MulticoreFuture) | parallel workers in sandbox | same |
| 14040733 | script timeout | compute budget | not generic (longer budget only) |
| 14946864 | script timeout | compute budget | not generic (longer budget only) |
| 15597345 | input data files not shipped (`sample_data.csv`, `ES2005_2020(30s).csv`, ...) | package incomplete | no: package truly incomplete for an offline run |

Summary:
- Already addressed in frozen v4i4 (b4/b5 only): 2 fully (16963156, 13350919), 2 in part (12637091, 12674972).
- v4i5 candidate classes (environment/install, generic):
  - GitHub-only R packages: 2.
  - Packages needing system libraries or a source build: 2.
  - install_version from CRAN Archive: 1.
  - The rpy2 bridge: 1.
  - Pins not isolating the shared library: 1.
  - Parallel workers in the sandbox: 2.
- Not generic:
  - Compute timeouts: 2.
  - Truly incomplete package (data not shipped): 1.

So most b3 could-not-run outcomes are environment/installation failures, not missing data. Only 1 of 15 is clearly a truly incomplete package.
