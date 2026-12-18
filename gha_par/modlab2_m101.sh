#!/bin/bash
# MODLAB-2, тест (KIDLAB-01, 14.12.2026): вход позиции для чтения от младшей цифры, модуль 101.
# Сиды 10–19, 100 000 шагов; входы none, phase, weight, noise; 4 прогона параллельно, по одному потоку BLAS.
# Ожидания и план разбора записаны после пилота (gha_out/modlab2_pilot/) и до теста: docs/2026-12-14_modlab2.md (коммит 38092579). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 100000 --seeds 10-19 --mods 101 --clocks none,phase,weight,noise --par 4
python3 kid/modlab.py "$OUT" --summary
