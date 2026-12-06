#!/usr/bin/env bash
# One-off sandbox setup for verify/. Installs into $VERIFY_HOME (default $HOME/verify-env). Nothing proprietary.
set -euo pipefail
H=${VERIFY_HOME:-$HOME/verify-env}; mkdir -p "$H"
# Python venv
[ -x "$H/pyenv/bin/python" ] || python3 -m venv "$H/pyenv"
"$H/pyenv/bin/pip" install -q "pandas<3" numpy sympy nbconvert nbformat ipykernel matplotlib networkx
# R via micromamba (conda-forge); apt not required
MM=${MICROMAMBA:-micromamba}
[ -x "$H/renv/bin/Rscript" ] || "$MM" create -y -p "$H/renv" -c conda-forge r-base=4.4 r-tidyverse r-fixest r-haven r-janitor r-modelsummary r-plm r-readxl r-scales r-xtable
# Lean 4 + Mathlib (prebuilt cache)
command -v lake >/dev/null || export PATH=$HOME/.elan/bin:$PATH
if [ ! -d "$H/leanv" ]; then
  mkdir -p "$H/leanv" && cd "$H/leanv"
  cat > lakefile.toml <<'T'
name = "leanv"
[[require]]
name = "mathlib"
git = "https://github.com/leanprover-community/mathlib4"
T
  curl -sL https://raw.githubusercontent.com/leanprover-community/mathlib4/master/lean-toolchain -o lean-toolchain
  lake update && lake exe cache get
fi
echo "export VERIFY_PYTHON=$H/pyenv/bin/python VERIFY_R_PREFIX=$H/renv VERIFY_LEAN_PROJECT=$H/leanv"
