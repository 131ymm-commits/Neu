#!/bin/bash
# KIDLAB-01: сравнение волн 5 (Шах), 6 (шаги как в Lean), 7 (приманка) с базой g7 и проверка повторяемости базы
# (lab5_g7 и lab7_g7 — один код для g7, два прогона; lab2_gru_len7 шёл с 16 задачами и в сверку не входит). Разведка, без вердикта. kid/lab_compare.py.
set -euo pipefail
OUT="$1"
pip install -q numpy
G=gha_out
python3 kid/lab_compare.py "$OUT/repro.json" $G/lab5_g7 $G/lab7_g7 --repro | tee "$OUT/repro.txt"
python3 kid/lab_compare.py "$OUT/wave5.json" $G/lab5_g7 $G/lab5_g7_noemo $G/lab5_g7_story $G/lab5_g7_fast $G/lab5_g7_dreamfresh | tee "$OUT/wave5.txt"
python3 kid/lab_compare.py "$OUT/wave5_vs_noemo.json" $G/lab5_g7_noemo $G/lab5_g7_fast | tee "$OUT/wave5_vs_noemo.txt"
python3 kid/lab_compare.py "$OUT/wave6.json" $G/lab5_g7 $G/lab6_g7_steps $G/lab6_g7_steps01 $G/lab6_g7_steps_shuf | tee "$OUT/wave6.txt"
python3 kid/lab_compare.py "$OUT/wave6_vs_shuf.json" $G/lab6_g7_steps_shuf $G/lab6_g7_steps $G/lab6_g7_steps01 | tee "$OUT/wave6_vs_shuf.txt"
python3 kid/lab_compare.py "$OUT/wave7.json" $G/lab7_g7 $G/lab7_g7_prime | tee "$OUT/wave7.txt"
