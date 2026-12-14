# REPRO_PLAN: verifying papers instead of predicting them

Status: v1, 4 Nov 2026. Goal: verify papers (rerun code, check math) rather than predict their impact.
(A) computationally reproduce empirical results from papers that ship code and data; (B) check theory
in Lean where feasible. Humans judge the ideas. A comes first. Nothing here contacts authors or journals.

## 1. Where papers with replication packages come from
Ranked by how machine-readable the deposit is:
1. **Zenodo** (REStud, EJ and others deposit there). Public REST API (`/api/records?q=...`), file lists with
   checksums, no login. The 2026 pilot packages came from here.
2. **openICPSR / AEA Data Editor** (AER, AEJs, AER:Insights, JEP). Every AEA paper since 2019 has a package
   that passed the Data Editor's own check. Download needs a free login, so v1 lists them only; we never create
   accounts automatically.
3. **Harvard Dataverse journal dataverses** (QJE, REStat, JPE-adjacent, many field journals). Public Dataverse
   API, anonymous download for most open files.
4. **NBER working papers that link code** (GitHub/Zenodo link in the abstract page or PDF). Newest results,
   but packages are often incomplete; lowest priority.
Discovery is a script that queries these APIs, records each package's DOI, file list, sizes, languages
(by extension) and README, and writes `repro/catalog.jsonl`. Official APIs only, rate limits respected.

## 2. Which packages are tractable (selection filter, applied in this order)
- **Data present**: README data-availability statement says all data are included, and the data files are in
  the archive. Any "confidential", "restricted", "licence", "secure", "cannot be shared" data for the target
  exhibit -> skip, verdict `not-runnable (confidential data)`.
- **Language**: R, Python, Julia run free on the box -> eligible. Stata or MATLAB only -> second tier (see 3).
- **Size**: archive <= 2 GB, expected runtime <= 2 h on the box (from the README); longer jobs need a note.
- **Target exhibit**: one headline table or main-text statistic per paper, named in the README exhibit map.
- **Reference values**: the numbers we compare against, in order of preference: (i) the published paper's
  table (manually transcribed once, with page reference); (ii) output files the authors ship in the package
  (`.tex`, logs, saved notebook outputs). The verdict JSON states which reference was used.

## 3. Box sandbox
- One working copy per package under the job folder; the original archive is never modified; SHA-256 of the
  archive recorded.
- R: conda-forge env via micromamba (apt mirrors are unreliable on the box). Python: a venv per package,
  pinned from the package's `requirements.txt`/`environment.yml` when given, else current versions + note.
- No network during the run except package install; a 2 h wall-clock limit per exhibit.
- **Stata/MATLAB are proprietary; we do not buy or pirate licences.** Owner decision 5 Nov 2026: keep packages
  **not runnable** now; later try **GNU Octave** for MATLAB `.m` when useful (no reliable free Stata substitute).
  Optional later path still on the shelf: translation of a `.do` file to R (`fixest`/`haven`) or Python
  (`pyfixest`) by a free LLM, then human-readable diff review. A translated run is always flagged
  `translated=true` and can never earn `reproduced`, only `partially` at best, because the translation itself is
  unverified. Octave is not installed or wired yet; the code-check path reports that cleanly when MATLAB-only
  packages are seen.
- Free LLMs only see code and README text with names stripped.

## 4. Verdict schema (one JSON per paper: `repro/results/<doi-slug>.json`)
```json
{
  "doi": "...", "package_doi": "...", "package_sha256": "...", "title": "...",
  "language": ["R"], "translated": false, "reference": "package_outputs|published_paper",
  "exhibits": [
    {"id": "Table A1", "file": "output/tables/table_a1.tex", "n_numbers": 25, "n_matched": 25,
     "rtol": 1e-6, "atol": 0, "verdict": "reproduced", "diff_log": "logs/table_a1.diff"}
  ],
  "paper_verdict": "reproduced|partially|failed|not-runnable",
  "blockers": ["..."], "env": {"R": "4.4", "packages": "..."},
  "wall_seconds": 38, "run_date": "2026-11-04", "script": "...", "notes": "..."
}
```
- Numbers are matched in order of appearance after formatting is stripped. Tolerance: rtol 1e-6 for
  deterministic code; for simulation/bootstrap output, rtol = the paper's reported precision (half a unit of
  the last printed digit) and the seed is recorded; unseeded simulation is compared against its own
  Monte-Carlo error and marked as such.
- Exhibit verdict: `reproduced` = every number within tolerance; `partially` = >= 90 % within tolerance or
  only ordering/formatting differences; `failed` = code runs but < 90 % match; `not-runnable` = code or data
  cannot run (missing data, proprietary software, broken environment) after <= 2 documented fixes.
- Paper verdict = worst exhibit verdict, except that `not-runnable` exhibits outside the target are listed but
  do not downgrade it.
- Every environment fix we make (version pin, path) is listed in `notes`; a fix that changes logic is not
  allowed.

## 5. Publishing
- The JSON per paper plus the diff log are committed to the repository (see `verify/demo/`).
- A `failed` verdict is reported as "we could not reproduce X with this environment", never as misconduct.

## 6. Lean feasibility (B), short
- Stack: Lean 4 + Mathlib (already installed on the box via elan).
- **Tractable now**: finite-dimensional, algebraic or order-theoretic results: existence/uniqueness of
  equilibrium in finite games, comparative statics via monotonicity (Topkis-style on lattices), convexity/
  concavity of payoff or cost functions, simple fixed-point or contraction arguments on R^n, revealed-preference
  and social-choice combinatorics (Arrow-type statements over finite sets), Bayes-rule/information-design
  identities on finite state spaces, closed-form steady states in small macro models.
- **Hard/expensive**: continuous-time stochastic models, general equilibrium with infinite commodity spaces,
  measure-theoretic mechanism design, numerical/quantitative results (not provable, only checkable).
- Workflow: pick theory papers whose main propositions are finite/algebraic; formalise the statement first
  (statement fidelity is the hard part and needs human review); then attempt the proof with free LLMs +
  Lean feedback; verdict `proved|statement-only|abandoned`, same JSON style. Start after A has 10 verdicts.

## 7. The tool: `verify/`

`verify/run.sh paper.pdf [code_dir_or_zip] [out_dir]` writes `report.md` and `report.json` with three sections:
(A) math check (sympy on symbolic claims, Lean 4 + Mathlib on up to 2 statements), (B) code check (sections 3-4
above, comparing regenerated outputs with the shipped outputs and looking the numbers up in the PDF text),
(C) AI referee (below). Usage is in `verify/README.md`.

## 8. AI referee and scoring rule

Several free models (default: two local Ollama models; OpenRouter `:free` optional) get the same blinded prompt:
the paper text with the title block, author names, URLs, emails and paths removed. Each returns JSON with
`importance`, `novelty`, `method_fit` (integers 1-5), up to 3 `key_risks`, and probabilities for binary
questions that can be settled later:

| id | resolves to 1 when |
|---|---|
| `p_headline_reproduces` | an independent rerun (ours, a data editor's, or a published replication) reproduces the headline estimate within rounding |
| `p_headline_robust` | a published robustness/replication study keeps sign and significance |
| `p_proof_gap` | an erratum, comment, or a failed formalisation documents a substantive gap (0 if no such report within 3 years) |
| `p_top_journal` | published in AER, Econometrica, JPE, QJE or REStud |

Every call is appended to `verify/ledger.jsonl` (append-only; never rewrite lines) with a UTC timestamp, the
PDF SHA-256, the prompt SHA-256, the raw-answer SHA-256 and a SHA-256 of the record itself. The ledger is
committed, so git history timestamps the predictions independently.

**Scoring.** For each referee r and resolved question i, with forecast p_i and outcome o_i in {0,1}:
Brier(r) = (1/N) * sum_i (p_i - o_i)^2. Lower is better; always answering 0.5 scores 0.25. Outcomes go in an
`outcomes.jsonl` (one line per paper and question, with a source), and `verify/score.py ledger outcomes` prints
Brier scores per referee. Unparseable answers are null and are not scored, but the null rate is reported per
referee. Human referees can be added later as more ledger lines with `referee: "human:<id>"` and are scored by
the same rule. 1-5 scores are not Brier-scored; they are compared with human scores by rank correlation once
humans exist. No outcome is ever filled in without a source.

## 9. Pilot (4 Nov 2026)
Kept small. Demo: *Measuring Markets for Network Goods* (open PDF, R package on Zenodo,
10.5281/zenodo.21419250); full report in `verify/demo/measuring_markets/`. Code check: reproduced, 492 numbers
regenerated, 0 mismatches against shipped outputs, 90 s. Second paper (network-formation test, Python notebooks,
10.5281/zenodo.19598770): notebook 0 matches except 12 tie-ordering differences out of 4,461 numbers; notebook 2
does not run with the shipped arc-list file (it holds only two vertex ids), so partial / not-runnable as shipped.
Cause not established; flagged, not attributed.
