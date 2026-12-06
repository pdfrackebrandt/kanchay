# Integrating Kanchay

This page is for engineers who want to run Kanchay behind their own product. You send a paper (and optionally its replication package) and get back a structured result with a Lean status, a replication status and logs.

What was tested on 6 Dec 2026 and what wasn't:

| Part | Status |
|---|---|
| HTTP API (`api/server.py`) | **Tested locally.** Uploaded PDF + zip, PDF by URL (with `KANCHAY_ALLOW_PRIVATE_URLS=1`, as the test server was local), a non-PDF rejected (400), an unsafe zip rejected (400), a private-address URL refused by default (400), a redirect to a non-allowlisted host refused (400), unknown job (404). The two synthetic packages gave the expected `checks` (see below). |
| JSON schema below | Matches the API's actual output on those runs. |
| Dockerfile | **Untested.** There was no container runtime on the build machine. |
| Badge spec | A proposal. Nothing implements it, and it isn't part of the API contract. The quickstart's synthetic packages (6 numbers) are below its 20-number threshold. |

## 1. API

> **Warning.** `replication.status = "replicated"` only means the package's code regenerated its own shipped outputs. It does not mean the paper's tables were checked, and a package that writes hard-coded tables passes it. Always gate on `replication.checks` (`tier` containing `invariant`, `metamorphic = passed`), as the badge spec does.

Run it:

```
pip install -r api/requirements.txt
VERIFY_PYTHON=/path/to/python-with-numpy-pandas uvicorn api.server:app --host 127.0.0.1 --port 8000
```

Endpoints:

| Method and path | Purpose |
|---|---|
| `POST /v1/checks` (multipart) | Start a check. Uploaded zips are checked for path traversal, symlinks and zip bombs before anything runs. URLs that resolve to private or loopback addresses are refused, including on each redirect hop, unless `KANCHAY_ALLOW_PRIVATE_URLS=1`. DNS rebinding between the check and the connection is not prevented, so use an egress proxy if that matters. `KANCHAY_URL_HOSTS=a.org,b.org` restricts fetches to those hosts. Fields: `paper` (PDF file) or `paper_url`; optional `code` (zip) or `code_url`; `skip_math` (default false); `skip_referee` (default true). Returns `202 {"job_id", "status": "queued", "poll"}`. |
| `GET /v1/checks/{job_id}` | Status while running; the result object below when done. |
| `GET /v1/checks/{job_id}/log` | Plain-text run log. |
| `GET /v1/checks/{job_id}/report` | The full raw `report.json` (every run command, error tail, per-file comparison, Lean source). |
| `GET /healthz` | Liveness. |

Example:

```
curl -F paper=@paper.pdf -F code=@replication.zip -F skip_math=true localhost:8000/v1/checks
curl localhost:8000/v1/checks/<job_id>
```

Result object (JSON Schema, draft 2020-12):

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "KanchayCheckResult",
  "type": "object",
  "required": ["job_id", "status"],
  "properties": {
    "job_id": {"type": "string"},
    "status": {"enum": ["queued", "running", "done", "error"]},
    "error": {"type": ["string", "null"]},
    "paper_sha256": {"type": ["string", "null"]},
    "code_version": {"type": ["string", "null"], "description": "git commit of the checker (or KANCHAY_VERSION)"},
    "lean": {
      "type": "object",
      "properties": {
        "status": {"enum": ["pass", "fail", "none", "not-run"],
                   "description": "pass = at least one statement verified in Lean and none failed; fail = a statement was refuted or conflicting; none = nothing could be stated/proved; not-run = maths check skipped"},
        "statements": {"type": "array", "items": {"type": "object", "properties": {
          "label": {"type": ["string", "null"]},
          "status": {"enum": ["verified", "not-falsified", "failed", "conflict", "unproven", "not-formalisable"]},
          "lean_status": {"type": ["string", "null"]}}}}
      }
    },
    "replication": {
      "type": "object",
      "properties": {
        "status": {"enum": ["replicated", "partial", "failed", "could-not-run", "not-run"]},
        "basis": {"type": "string", "description": "What was compared. Currently always the package's shipped outputs, not the paper's tables."},
        "numbers_compared": {"type": ["integer", "null"]},
        "mismatches": {"type": ["integer", "null"]},
        "wall_seconds": {"type": ["number", "null"]},
        "why": {"type": ["string", "null"]},
        "checks": {"type": "object", "properties": {
          "tier": {"type": ["string", "null"], "description": "e.g. reproduced+invariant (numbers match AND stress tests pass) vs reproduced"},
          "metamorphic": {"type": ["string", "null"], "description": "passed / failed / skipped: do outputs move as they should when the data are perturbed"},
          "known_truth": {"type": ["string", "null"], "description": "recovered / not-recovered: is a planted effect recovered"},
          "hygiene_issues": {"type": "integer"}}}
      }
    },
    "ai_opinion": {"type": "object", "properties": {"calibrated": {"const": false}, "mean": {"type": ["object", "null"]}}},
    "logs": {"type": "string"},
    "report": {"type": "string"}
  }
}
```

The mapping from the checker's verdicts is `reproduced → replicated`, `partial → partial`, `failed → failed`, and `not-runnable → could-not-run`.

Tested output for a package that writes a hard-coded table:

```json
{"status": "done",
 "replication": {"status": "replicated", "numbers_compared": 6, "mismatches": 0,
   "basis": "regenerated numbers vs the outputs shipped in the package (rtol 1e-6), not vs the paper's tables",
   "checks": {"tier": "reproduced", "metamorphic": "failed", "known_truth": "not-recovered", "hygiene_issues": 2}},
 "lean": {"status": "not-run", "statements": []}}
```

An integrator must read `checks`, not just `status`. Here `status` is `replicated` only in the narrow sense that the numbers regenerate; the failed stress tests show that the table doesn't depend on the data. A correct package gets `tier: reproduced+invariant`, `metamorphic: passed`, `known_truth: recovered`.

Operational notes:
- **Untrusted code.** `verify/run.sh` runs package code under bubblewrap: no network, a read-only root, a private `/tmp`, hidden home/work directories, rlimits on memory, CPU, file size and process count. Treat the host as disposable anyway, and don't run the API on a machine holding secrets. Inside the sandbox the package gets a cleared environment: only an allowlist (PATH, HOME, TMPDIR, LANG, PYTHONPATH) passes, and names containing KEY/TOKEN/SECRET/PASSWORD/CREDENTIAL are dropped (`verify/sandbox.py`). The API process itself still sees its full environment, so don't give it secrets.
- **Package installs run on the host, not in the sandbox.** Before the sandboxed run, `verify/pkg_install.py` installs the CRAN/PyPI packages the scripts name (by name, from the public indexes, into `VERIFY_PKG_CACHE`), and the sandbox mounts that cache read-only. That install step has network access and runs the packages' own install scripts outside the sandbox. A malicious package could name a malicious PyPI/CRAN package, so run the whole service on a disposable VM. The package's own code runs with no network.
- **Runtime and memory.** Small packages take seconds; Network Goods took about 1–2 min. Real held-out packages often ran for hours (per-script limit 2 h; one ran about 16 h in total). Several were killed for running out of memory on a 15 GB host. Plan for at least 8–16 GB RAM per worker and a job queue (`KANCHAY_WORKERS`, default 1; `KANCHAY_JOB_TIMEOUT`, default 3 h).
- **Expect could-not-run most of the time** on real packages today: 27 of 40 held-out packages (see README). Stata and MATLAB packages are not runnable.
- **Lean** needs a model endpoint for translation and Lean 4 + Mathlib (`verify/setup.sh`). Held-out results so far: 0 proved out of 195 claims. Treat a `pass` as rare and verify it by reading the Lean statement in `report`.
- Jobs live under `KANCHAY_DATA` (default `/tmp/kanchay-api`), with no database and no cleanup. Delete old job directories yourself, and expect running jobs to be lost on restart.
- The API has no authentication or rate limiting. Put it behind your own gateway. `GET .../report` returns full run commands and error tails, which can include package file paths. Don't expose it to the public as is.

## 2. Self-hosting with Docker (untested)

```
docker build --build-arg KANCHAY_VERSION=$(git rev-parse HEAD) -t kanchay .
docker run --rm -p 8000:8000 -v kanchay-data:/data --security-opt seccomp=unconfined --cap-add SYS_ADMIN kanchay
```

The image has Python, R (Debian `r-base-core`), bubblewrap and poppler. It runs as a non-root user with a healthcheck, and sets `VERIFY_SKIP_MATH=1` because it does not include Lean/Mathlib (several GB; add `verify/setup.sh`'s Lean step and unset it if needed) or the R packages a given paper needs (installed per package at run time, which needs network during install). bubblewrap inside a container needs user namespaces, hence the flags above. They weaken the container boundary, so run it on a dedicated VM. **Not built or run yet.**

## 3. Badge spec (proposal) for posts that cite a paper

Each badge links to the evidence: the job's `report.json` and log, pinned by `paper_sha256` and the code version (git commit).

| Badge | Exact criteria | It must never claim |
|---|---|---|
| **Code reruns** | `replication.status = replicated`, `mismatches = 0`, `numbers_compared ≥ 20`, `checks.metamorphic = passed`, `checks.tier` contains `invariant`. | That the paper's conclusions are right; that the numbers match the paper's tables (the basis is the shipped outputs); anything about data the package didn't ship. |
| **Code partly reruns** | `replication.status = partial`. | That the paper replicates. Show the share of numbers matched. |
| **Proof checked (Lean)** | At least one statement `verified`, the Lean statement shown on the evidence page, and a human or a second independent model confirming the statement is faithful to the paper. | That the whole paper is correct; that unformalised claims hold. A vacuous or unfaithful statement proves nothing. |
| **Could not check** | `could-not-run`, `none`, or `not-run`. | That the paper is wrong. This means "we could not reproduce it in this environment", most often because of missing data or software. |

Never show a badge for AI-opinion scores; they are uncalibrated. Never show a "fraud" or "misconduct" label: a mismatch is a prompt for human follow-up, not a finding. A badge is a claim about one run of one version of the code. Rerunning with a newer version can change it, so the badge should show its date.

## 4. Tests

```
python3 -m unittest discover -s platform/tests
VERIFY_PYTHON=... VERIFY_R_PREFIX=... python3 -m unittest web/tests/test_units.py web/tests/test_compare.py web/tests/test_score.py \
  web/tests/test_known_truth_fixtures.py web/tests/test_metamorphic.py web/tests/test_chance.py web/tests/test_stats.py \
  web/tests/test_run_errors.py web/tests/test_hygiene.py web/tests/test_ots_stamp.py web/tests/test_mutate.py \
  web/tests/test_known_truth.py web/tests/test_e2e.py
```

These are the modules the project's CI list runs; the other `web/tests` files are version-specific detector tests and can be run the same way. R-based tests need R (`VERIFY_R_PREFIX`) and the end-to-end tests need bwrap, prlimit and pdfinfo.
