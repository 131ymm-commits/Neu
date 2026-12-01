#!/bin/bash
# CHILD-03: «мутанты до прогона», пятая редакция — код после совета 81: 75 испорченных копий — кода анализа (блок Б и общий код разложения, блок А, отбор задач) и правил реестра (report_tables03.py, 11 подмен).
# Первый прогон (child03_mutants, 34 подмены) пропустил одну; пробел в самопроверке закрыт, добавлены подмены для блока А.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/child03_analyze.py $E/child03a_analyze.py $E/report_tables03.py $E/select_tasks.py $E/design_stats.py $E/mutants03.py $E/child02_analyze.py $E/child01_analyze.py $E/stats01.py; } | tee "$OUT/machine.txt"
W=$(mktemp -d); cp -r "$E/." "$W/"; cd "$W"
T0=$(date +%s); python3 mutants03.py "$OUT" > "$OUT/mutants03.log" 2>&1 && c=0 || c=$?; echo "mutants03.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
tail -1 "$OUT/mutants03.log" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
