#!/bin/bash
# GENOME, разбор разведки на раннере (14.12.2026): 9 имитаций удвоения генома + контроль grow_mut (сиды 90–99, 800 дней) рядом с пилотом matmul2_pilot (H 90)
# и ветвями dup и grow волны DUP. Исходы ожиданий Z1–Z13 (docs/2026-12-14_kid_genome.md, коммиты 10b47100 и d8419c5d) — kid/genome_compare.py.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 kid/genome_compare.py --selftest | tee "$OUT/selftest.txt"
P="gha_out/matmul2_pilot_a gha_out/matmul2_pilot_b gha_out/matmul2_pilot_c"
{
echo "=== пилот (g7_msb_df, H 90, 800 дней)"
python3 kid/matmul2_read.py $P --json "$OUT/pilot.json"
for arm in dup grow; do
  echo; echo "=== $arm (волна DUP); база — пилот"
  python3 kid/matmul2_read.py gha_out/kdup_${arm}_a gha_out/kdup_${arm}_b gha_out/kdup_${arm}_c --base $P --json "$OUT/$arm.json"
done
for arm in frac_div frac_rand mut dup_mut ssd_imp ssd_rand ssd_drip dup_early dup3 grow_mut; do
  echo; echo "=== g_$arm; база — пилот (прежние задачи; журнал до первого события генома)"
  python3 kid/matmul2_read.py gha_out/kgen_${arm}_a gha_out/kgen_${arm}_b gha_out/kgen_${arm}_c --base $P --json "$OUT/g_$arm.json"
done
echo; echo "=== сравнение ветвей и исходы Z1–Z13"
python3 kid/genome_compare.py --dir "$OUT"
} | tee "$OUT/summary.txt"
