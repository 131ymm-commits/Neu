#!/bin/bash
# NUMERO-02, ворота совета 96: равномерность скрытых цифр, мутанты (сдвиг, утечка), мощность на выражениях грамматики, семейства целей.
# Настоящие цели теста не считаются (только их значения для семейств).
set -euo pipefail
OUT="$(realpath "$1")"; E=experiments/2026-12-21_NUMERO-02
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?}"; sha256sum $E/numero2.py; } | tee "$OUT/machine.txt"
cd $E
python3 numero2.py select ../../gha_out/numero01_test/allascii.txt ../../gha_out/numero01_test/targets_test.json "$OUT/targets_fresh.json" > "$OUT/select.log" 2>&1; echo "select: код $?" | tee -a "$OUT/steps.txt"
cmp <(python3 -c "import json;print(sorted(json.load(open('$OUT/targets_fresh.json'))['kept']))") <(python3 -c "import json;print(sorted(json.load(open('../../gha_out/numero02_calib/targets_fresh.json'))['kept']))") && echo "состав целей не изменился" | tee -a "$OUT/steps.txt"
python3 numero2.py gates "$OUT" ../../gha_out/numero01_test/allascii.txt "$OUT/targets_fresh.json" > "$OUT/gates.log" 2>&1; echo "gates: код $?" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
