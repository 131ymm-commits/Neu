#!/bin/bash
# DUP (14.12.2026; слова автора: «У жизни было несколько этапов с удвоением генов. Х2. Попробуй тот же трюк с малышом»): ветвь dup2 — g7h45_msb_df_dup2, сиды 94–97 (пилотные, в тест не войдут).
# Устройство и ожидания Y1–Y12 — docs/2026-12-14_kid_dup.md (коммит edee6730, до запуска). Уроки матриц (KID_TASKS=matmul), 800 дней, как пилот matmul2_pilot.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_dup.py | tee "$OUT/test_dup.txt"
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
export LAB_PAR=4
KID_TASKS=matmul python3 kid/lab.py g7h45_msb_df_dup2 94 97 800 "$OUT"
