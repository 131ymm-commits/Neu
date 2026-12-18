#!/bin/bash
# MODLAB-4, тест (KIDLAB-01, 14.12.2026): длины обучения 1–13. Счётчик по модулю 5–8, проверка на длинах 14–28.
# Сиды 10–19, 100 000 шагов; 4 прогона параллельно, по одному потоку BLAS.
# Ожидания и план записаны после пилота (gha_out/modlab4_pilot/) и до теста: docs/2026-12-14_modlab2.md (коммит e5a3888d). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 100000 --seeds 10-19 --mods 5,6,7,8 --count --tmax 13 --par 4
python3 kid/modlab.py "$OUT" --summary
