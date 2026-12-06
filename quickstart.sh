#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
for t in bwrap prlimit pdftotext python3; do command -v "$t" >/dev/null || { echo "missing: $t (install bubblewrap, util-linux, poppler-utils, python3)" >&2; exit 1; }; done
[ -x .venv/bin/python ] || { python3 -m venv .venv && .venv/bin/pip install -q numpy "pandas<3"; }
export VERIFY_PYTHON=$PWD/.venv/bin/python VERIFY_SKIP_MATH=1 VERIFY_SKIP_REFEREE=1
for pkg in ols_correct_py hardcoded_py; do
  bash verify/run.sh web/tests/fixtures/tiny.pdf verify/fixtures/known_truth/$pkg quickstart_out/$pkg >/dev/null
  .venv/bin/python - "$pkg" <<'P'
import json, sys
c = json.load(open(f"quickstart_out/{sys.argv[1]}/report.json"))["code"]
m = c.get("metamorphic") if isinstance(c.get("metamorphic"), dict) else {}
print(f"{sys.argv[1]:16} verdict={c['verdict']:11} tier={c.get('tier')}  numbers={c['numbers_compared']} mismatches={c['mismatches']}  metamorphic={m.get('status')}  known_truth={(c.get('known_truth') or {}).get('status')}")
P
done
echo "Full reports: quickstart_out/*/report.md"
