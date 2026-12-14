#!/bin/bash
# v5.3 dev validation (dev packages only). Lanes: regression (21419250, 15044955), fixture, 3 repair packages.
cd /workspace/rivendell/verify/formal
set -a; . /workspace/ecc-jobs/pantera.env; set +a
export VERIFY_R_PREFIX=/workspace/repro/renv VERIFY_PYTHON=/workspace/repro/pyenv/bin/python
O=/workspace/repro/v53dev; T=v5_3/TARGETS_DEV_V5_3.json
DEV=/workspace/rivendell/verify/formal/sets/code_dev.json; DEV3=/workspace/lean_eval/code/dev3_manifest.json
( CODE_EVAL_WORK=/workspace/repro/infra_v5/work_v53_reg python3 v5_3/code_eval_v5_3.py run $DEV $O/reg --targets $T 21419250 15044955 ) > $O/reg.log 2>&1 &
( CODE_EVAL_WORK=/workspace/repro/infra_v5/work_v53_fx python3 v5_3/code_eval_v5_3.py run $O/fx_manifest.json $O/fxdet --targets $T 99000001 && python3 v5_3/driver_v5_3.py $O/fx_manifest.json $O/fxdet $O/fxrep 99000001 --targets $T ) > $O/fx.log 2>&1 &
for id in 19614763 19568729 19866751; do ( python3 v5_3/driver_v5_3.py $DEV3 /workspace/repro/v5dev/det $O/rep $id --targets $T ) > $O/rep_$id.log 2>&1 & done
wait
