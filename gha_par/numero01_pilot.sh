#!/bin/bash
# NUMERO-01, пилот (ворота 1): сид 99 не входит в тест (тест — сид 2026). L=4, 2000 случайных целей на цель. Смотреть: время, число значений, контроли.
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-01
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero.py; } | tee "$OUT/machine.txt"
for L in 3 4; do python3 $E/numero.py pilot "$OUT" 99 $L 2000 > "$OUT/pilot_L$L.log" 2>&1; echo "L=$L: код $?" | tee -a "$OUT/steps.txt"; done
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
