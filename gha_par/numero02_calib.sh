#!/bin/bash
# NUMERO-02: заглушки, отбор свежих целей, калибровка p0 на случайных числах. Настоящие цели не считаются.
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-02
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero2.py experiments/2026-12-21_NUMERO-01/numero.py; } | tee "$OUT/machine.txt"
cd $E
python3 numero2.py stub "$OUT" > "$OUT/stub.log" 2>&1; echo "stub: код $?" | tee -a "$OUT/steps.txt"
python3 numero2.py select ../../gha_out/numero01_test/allascii.txt ../../gha_out/numero01_test/targets_test.json "$OUT/targets_fresh.json" > "$OUT/select.log" 2>&1; echo "select: код $?" | tee -a "$OUT/steps.txt"
python3 numero2.py calib "$OUT" > "$OUT/calib.log" 2>&1; echo "calib: код $?" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
