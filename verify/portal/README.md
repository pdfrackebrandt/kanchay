# Kanchay verification portal

Upload a paper PDF + replication package (.zip) and get a verifiable badge, an embeddable SVG and a JSON audit certificate.
Standard-library Python only (no installs, ~180 KB). The backend runs the real Kanchay v5.2 engine unchanged:
`formal/v5/paper_table_v5.py` (published-table targets frozen from the PDF before any run, hidden from the runner),
`formal/v5/code_eval_v5.py` (bwrap sandbox, deterministic arm), `formal/v5/driver_v5.py` (optional blinded repair agent,
Qwen 3.8 27B, local). Shipped-output matches and published-table matches are always reported separately.

    ./run_portal.sh --bg        # http://127.0.0.1:8765 (next free port if taken; see data/portal.port)
    python3 test_portal.py      # HTML, /health, archive, SVG checks
    python3 test_portal.py --e2e PACKAGE.zip PAPER.pdf   # full upload -> badge -> certificate

Endpoints: `/`, `/archive`, `/verify/<id>`, `/health`, `/api/archive`, `/api/upload?kind=package|paper&name=` (raw body),
`/api/jobs` (POST JSON {package, paper, title, doi, repair}), `/api/jobs/<id>`, `/api/jobs/<id>/certificate.json`, `/badge/<id>.svg`.

Disk: uploads and unpacked job files live under /work/repro/infra_v5/portal_tmp and are deleted after scoring; only
`data/jobs/<id>/{meta,status,report}.json` (~10 KB) is kept. Jobs run one at a time and wait while free disk < 6 GB or RAM < 3 GB.

Archive (`archive.py`): real results only, read from run artefacts (each entry names its source file): the Network Goods dev
reference, the 40 held-out v4i5b packages (b3/b4/b5) and the b6c v5.2 batch (deterministic + repair arm, live while it runs).
