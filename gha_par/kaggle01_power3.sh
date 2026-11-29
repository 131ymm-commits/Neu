#!/bin/bash
# KAGGLE-01: расчёт мощности (kg_power.py) по пилоту после правок совета 52; K4 — на числе соревнований теста без p > 0,5.
# Третья версия задания: счёт идёт в копии каталога опыта. Первые две писали kg_power.json в отслеживаемый файл checkout'а —
# из-за этого «git pull --rebase» в шаге коммита отказывал (unstaged changes), и вывод не попал в ветку (ERRORS № 241 этой ветки).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-29_KAGGLE-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/pilot_results.json $E/kg_verdicts.py $E/kg_power.py $E/competitions_split.json; } | tee "$OUT/machine.txt"
W=$(mktemp -d); cp -r "$E/." "$W/"; cd "$W"
python3 kg_verdicts.py selftest > "$OUT/selftest_verdicts.log" 2>&1 && c=0 || c=$?; echo "самопроверка вердиктов: код $c" | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 kg_power.py > "$OUT/kg_power.log" 2>&1 && c=0 || c=$?; echo "kg_power.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cp kg_power.json "$OUT/" || echo "нет kg_power.json" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
