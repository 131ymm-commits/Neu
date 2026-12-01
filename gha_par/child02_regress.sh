#!/bin/bash
# CHILD-02 (О6): child02.py для прежних ветвей должен давать побитово то же, что child01.py в архиве CHILD-01 (6 случаев, поля code и sec не сравниваются).
# Это и проверка кода (новая ветвь не задела старые), и проверка площадки (архив считан в контейнере сессии 28.11).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-29_CHILD-02; A=experiments/2026-11-28_CHILD-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/child02.py $E/regress.py $E/evo01.py $E/evo02.py $E/evo03.py $E/truth.py $A/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/e" "$W/a" "$W/o"; cp -r "$E/." "$W/e/"; tar xzf "$A/runs.tar.gz" -C "$W/a"
cd "$W/e"; T0=$(date +%s); python3 regress.py "$W/a/runs" "$W/o" > "$OUT/regress.log" 2>&1 && c=0 || c=$?; echo "regress.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cp "$W/o/regress.json" "$OUT/" || echo "нет regress.json" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
