#!/bin/bash
# MATMUL-2, разбор второй разведки на раннере: ветви long, h180, ms60 (сиды 90–99) рядом с пилотом matmul2_pilot (g7_msb_df, H 90, 800 дней).
# Прежние 24 задачи: h180 и ms60 — против пилота с матрицами (тот же возраст 800 дней); long — без базы (2400 дней, архива того же возраста нет).
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
P="gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c"
{
echo "=== пилот (g7_msb_df, 800 дней) — та же мера 4–7 для сравнения"
python3 kid/matmul2_read.py $P --json "$OUT/pilot.json"
echo; echo "=== long (2400 дней)"
python3 kid/matmul2_read.py gha_out/matmul2_x_long_a gha_out/matmul2_x_long_b gha_out/matmul2_x_long_c --json "$OUT/long.json"
echo; echo "=== h180 (H 180, 800 дней); база прежних задач — пилот с матрицами"
python3 kid/matmul2_read.py gha_out/matmul2_x_h180_a gha_out/matmul2_x_h180_b gha_out/matmul2_x_h180_c --base $P --json "$OUT/h180.json"
echo; echo "=== ms60 (новая ступень до 60 дней, 800 дней); база прежних задач — пилот с матрицами"
python3 kid/matmul2_read.py gha_out/matmul2_x_ms60_a gha_out/matmul2_x_ms60_b gha_out/matmul2_x_ms60_c --base $P --json "$OUT/ms60.json"
} | tee "$OUT/summary.txt"
