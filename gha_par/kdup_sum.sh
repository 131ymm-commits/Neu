#!/bin/bash
# DUP, разбор разведки на раннере (14.12.2026): ветви dup, dup0, dup2, grow (сиды 90–99, 800 дней) рядом с пилотом matmul2_pilot (H 90)
# и ветвью h180 второй разведки (H 180 с рождения). Исходы ожиданий Y1–Y12 (docs/2026-12-14_kid_dup.md, коммит edee6730) — kid/dup_compare.py.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/dup_compare.py --selftest | tee "$OUT/selftest.txt"
P="gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c"
{
echo "=== пилот (g7_msb_df, H 90, 800 дней)"
python3 kid/matmul2_read.py $P --json "$OUT/pilot.json"
echo; echo "=== h180 (H 180 с рождения) — только для сравнения R"
python3 kid/matmul2_read.py gha_out/matmul2_x_h180_a gha_out/matmul2_x_h180_b gha_out/matmul2_x_h180_c --base $P --json "$OUT/h180.json"
for arm in dup dup0 dup2 grow; do
  echo; echo "=== $arm; база — пилот (прежние задачи; журнал до удвоения)"
  python3 kid/matmul2_read.py gha_out/kdup_${arm}_a gha_out/kdup_${arm}_b gha_out/kdup_${arm}_c --base $P --json "$OUT/$arm.json"
done
echo; echo "=== сравнение ветвей и исходы Y1–Y12"
python3 kid/dup_compare.py --dir "$OUT"
} | tee "$OUT/summary.txt"
