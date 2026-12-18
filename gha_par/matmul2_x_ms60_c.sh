#!/bin/bash
# MATMUL-2, вторая разведка (14.12.2026, после пилота): ветвь ms60 — «терпеливый учитель»: новая ступень держится до 60 дней вместо 15. Уроки матриц (KID_TASKS=matmul), сиды 98–99 (пилотные, в тест не войдут).
# Меняется одно против пилота matmul2_pilot (g7_msb_df, 800 дней). Раз в 100 дней в журнале — точность по длинам (mm_len). Ожидания X1–X6 — docs/2026-12-14_matmul2.md, до результатов.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LAB_PAR=4
KID_TASKS=matmul python3 kid/lab.py g7_msb_df_ms60 98 99 800 "$OUT"
