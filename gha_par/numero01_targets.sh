#!/bin/bash
# NUMERO-01: сверка значений набора теста двумя источниками CODATA 2022 (NIST и scipy). Статистика опыта не считается.
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-01
python3 -m pip install -q scipy
python3 -c "import scipy, platform; print('версии: python', platform.python_version(), 'scipy', scipy.__version__)" | tee "$OUT/versions.txt"
curl -sfL -o "$OUT/allascii.txt" https://physics.nist.gov/cuu/Constants/Table/allascii.txt
head -12 "$OUT/allascii.txt" | tee "$OUT/nist_head.txt"; sha256sum "$OUT/allascii.txt" $E/verify_targets.py | tee "$OUT/machine.txt"
python3 $E/verify_targets.py "$OUT/allascii.txt" "$OUT/targets_test.json" 2>&1 | tee "$OUT/verify.log"
# повтор после исправления порядка полей (21.12.2026)
