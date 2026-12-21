#!/bin/bash
# NUMERO-01 (ред. 2): заглушки, отбор набора теста по правилам, калибровка нуля и мощность. Покрытие целей теста НЕ считается.
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-01
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
curl -sfL -o "$OUT/allascii.txt" https://physics.nist.gov/cuu/Constants/Table/allascii.txt
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero.py "$OUT/allascii.txt" gha_out/numero01_targets/allascii.txt; } | tee "$OUT/machine.txt"
cd $E
python3 numero.py stub "$OUT" > "$OUT/stub.log" 2>&1; echo "stub: код $?" | tee -a "$OUT/steps.txt"
python3 numero.py select "$OUT/allascii.txt" "$OUT/targets_test.json" > "$OUT/select.log" 2>&1; echo "select: код $?" | tee -a "$OUT/steps.txt"
python3 numero.py calib "$OUT" > "$OUT/calib.log" 2>&1; echo "calib: код $?" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
