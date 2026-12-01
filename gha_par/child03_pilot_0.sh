#!/bin/bash
# CHILD-03 (О6c, задачи без потолка): пилот, часть 0 из 4 (сиды 970–979; задачи T1, T3, T7, T8, T9; 11 ветвей: 550 прогонов на 4 части).
# Счёт — в копии каталога опыта: задание не меняет отслеживаемые файлы checkout'а (ERRORS № 241 ветки cool-noether).
set -euo pipefail
OUT="$(realpath "$1")"; K=0; N=4
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/child03.py $E/run_child03.py $E/evo01.py $E/evo02.py $E/evo03.py $E/evo04.py $E/truth.py; } | tee "$OUT/machine.txt"
W=$(mktemp -d); cp -r "$E/." "$W/"; cd "$W"
T0=$(date +%s); python3 run_child03.py pilot $K $N "$W/runs" > "$OUT/run.log" 2>&1 && c=0 || c=$?; echo "run_child03.py pilot $K $N: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
tar --sort=name --mtime='2026-11-30 00:00Z' --owner=0 --group=0 --numeric-owner -cf - runs | gzip -n > "$OUT/runs.tar.gz"
echo "файлов прогона: $(ls runs | wc -l); sha256 архива: $(sha256sum < "$OUT/runs.tar.gz" | cut -c1-64)" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
