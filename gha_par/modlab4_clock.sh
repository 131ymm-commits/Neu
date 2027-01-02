#!/bin/bash
# MODLAB-4, тест (KIDLAB-01, 14.12.2026): длины обучения 1–13. a mod 7 от младшей цифры с входами none, phase, weight, noise; проверка на 20 и 26 цифрах.
# Сиды 10–19, 100 000 шагов; 4 прогона параллельно, по одному потоку BLAS.
# Ожидания и план записаны после пилота (gha_out/modlab4_pilot/) и до теста: docs/2026-12-14_modlab2.md (коммит e5a3888d). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 100000 --seeds 10-19 --mods 7 --clocks none,phase,weight,noise --tmax 13 --par 4
python3 kid/modlab.py "$OUT" --summary
