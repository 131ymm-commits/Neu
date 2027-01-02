#!/bin/bash
# MODLAB-5, тест, часть A (KIDLAB-01, 14.12.2026): a mod 7 от младшей цифры, длины обучения 1–13, входы none, phase, weight, noise; 300 000 шагов.
# Сиды 10–14 (часть B — 15–19, gha_par/modlab5_b.sh); 4 прогона параллельно, по одному потоку BLAS. Пилот — gha_out/modlab5_pilot/ (сид 99).
# Ожидания S1–S10 записаны после пилота и до теста: docs/2026-12-14_modlab2.md, раздел MODLAB-5 (коммит 709dbb01). Сводка — после обеих частей (modlab5_sum). Разведка.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 300000 --seeds 10-14 --mods 7 --clocks none,phase,weight,noise --tmax 13 --par 4
python3 kid/modlab.py "$OUT" --summary
