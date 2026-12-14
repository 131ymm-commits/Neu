#!/bin/bash
# KIDLAB-01, волна 11 (14.12.2026): повтор волны 10: та же доза на случайных примерах. Ветвь g7_hint_moralrand, сиды 110–119, 800 дней; 4 сида параллельно (LAB_PAR=4), по одному потоку BLAS.
# Ожидания и план разбора записаны до прогона: docs/2026-12-14_kid_wave11.md (коммит 3e498194). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LAB_PAR=4
python3 kid/lab.py g7_hint_moralrand 110 119 800 "$OUT"
