#!/usr/bin/env bash
# verify/run.sh paper.pdf [code_dir_or_zip] [out_dir]
# Free models only (VERIFY_LLM, default local Ollama). Missing local models are skipped, never pulled. See verify/README.md.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
PDF=$(realpath "$1"); CODE=${2:-}; OUT=${3:-verify_out/$(basename "$PDF" .pdf)}
mkdir -p "$OUT"; OUT=$(realpath "$OUT")
[ -d "$OUT/../" ] || exit 1
PY=${VERIFY_PYTHON:-python3}
export PATH="${VERIFY_R_PREFIX:+$VERIFY_R_PREFIX/bin:}$HOME/.elan/bin:$PATH"
pdftotext -layout "$PDF" "$OUT/paper.txt"
if [ "${VERIFY_SKIP_MATH:-0}" != 1 ]; then
  echo "[verify] math check…"; "$PY" "$HERE/math_check.py" "$OUT/paper.txt" "$OUT/math.json" || echo "[verify] math check errored"
fi
if [ -n "$CODE" ]; then
  echo "[verify] code check…"; "$PY" "$HERE/code_check.py" "$(realpath "$CODE")" "$OUT/paper.txt" "$OUT/work" "$OUT/code.json" || echo "[verify] code check errored"
fi
if [ "${VERIFY_SKIP_REFEREE:-0}" != 1 ]; then
  echo "[verify] AI referee…"; "$PY" "$HERE/referee.py" "$OUT/paper.txt" "$(sha256sum "$PDF" | cut -d' ' -f1)" "$OUT/referee.json" || echo "[verify] referee errored"
fi
if [ "${VERIFY_SKIP_STATS:-0}" != 1 ]; then
  echo "[verify] stats check…"; "$PY" "$HERE/stats.py" "$OUT/paper.txt" "$OUT/stats.json" || echo "[verify] stats check errored"
fi
"$PY" "$HERE/report.py" "$OUT" "$PDF"
