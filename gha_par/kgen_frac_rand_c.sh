#!/bin/bash
# GENOME (14.12.2026; слова автора: «Найди что удвоение генома делало с живыми организмами. Преогромно сэмитируй»): ветвь frac_rand — g_frac_rand, сиды 98–99 (пилотные, в тест не войдут).
# Устройство и ожидания — docs/2026-12-14_kid_genome.md: Z1–Z12 в коммите 10b47100, ветвь grow_mut и Z13 в коммите d8419c5d, оба до запуска. Уроки матриц (KID_TASKS=matmul), 800 дней, как пилот matmul2_pilot.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_dup.py | tee "$OUT/test_dup.txt"
python3 kid/test_genome.py | tee "$OUT/test_genome.txt"
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
export LAB_PAR=4
KID_TASKS=matmul python3 kid/lab.py g_frac_rand 98 99 800 "$OUT"
