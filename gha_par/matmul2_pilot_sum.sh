#!/bin/bash
# MATMUL-2: разбор пилота (сиды 90–99, задания matmul2_pilot_a/b/c) против архива lab11_g7_msb_df — на раннере (правило «все эксперименты на сторонних серверах»).
# Отсюда — числа для предрегистрации: открытие и освоение новых задач, точность по длинам, разброс прежних задач и мощность.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/matmul2_read.py gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c --base gha_out/lab11_g7_msb_df --json "$OUT/pilot.json" | tee "$OUT/summary.txt"
