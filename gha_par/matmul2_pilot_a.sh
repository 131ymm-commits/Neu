#!/bin/bash
# MATMUL-2, пилот (14.12.2026; слова автора: «Хм а попробуй научить его матрицы перемножать»): малыш g7_msb_df с пятью уроками матриц
# (KID_TASKS=matmul: строка на столбец и 4 клетки 2×2 mod 10 — задачи 24–28, открываются после 24 прежних). Сиды 90–93 в тест не войдут.
# Пилот до предрегистрации: когда открываются и осваиваются новые задачи, точность по длинам (mm_len), забывание прежних 24 против архива lab11_g7_msb_df.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LAB_PAR=4
KID_TASKS=matmul python3 kid/lab.py g7_msb_df 90 93 800 "$OUT"
