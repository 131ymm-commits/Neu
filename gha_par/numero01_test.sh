#!/bin/bash
# NUMERO-01: тест по PREREG ред. 3 (коммит регистрации 92e7b828). Набор — правила §2 по свежей таблице NIST; нуль — пулы калибровки.
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-01
git merge-base --is-ancestor 92e7b828 HEAD && echo "регистрация 92e7b828 — предок HEAD" | tee "$OUT/steps.txt"
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
curl -sfL -o "$OUT/allascii.txt" https://physics.nist.gov/cuu/Constants/Table/allascii.txt
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero.py $E/PREREG-NUMERO-01.md "$OUT/allascii.txt" gha_out/numero01_calib/calib_pools.json; git diff --stat 92e7b828 HEAD -- $E/numero.py; } | tee "$OUT/machine.txt"
cd $E
python3 numero.py select "$OUT/allascii.txt" "$OUT/targets_test.json" > "$OUT/select.log" 2>&1; echo "select: код $?" | tee -a "$OUT/steps.txt"
python3 numero.py test "$OUT/targets_test.json" ../../gha_out/numero01_calib/calib_pools.json "$OUT" > "$OUT/test.log" 2>&1; echo "test: код $?" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
