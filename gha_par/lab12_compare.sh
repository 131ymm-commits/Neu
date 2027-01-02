#!/bin/bash
# KIDLAB-01: разбор волны 12 (тройка msb + dreamfresh + steps против ветвей волны 11 тех же сидов 110–119).
# План записан до прогона: docs/2026-12-14_kid_wave12.md, «План разбора» (коммит bce551a5). Разведка, без вердикта. kid/lab_compare.py.
set -euo pipefail
OUT="$1"
pip install -q numpy
G=gha_out
python3 kid/lab_compare.py "$OUT/wave12.json" $G/lab11_g7_msb $G/lab11_g7_msb_df $G/lab11_g7_msb_steps $G/lab12_g7_msb_df_steps | tee "$OUT/wave12.txt"
python3 kid/lab_compare.py "$OUT/wave12_vs_df.json" $G/lab11_g7_msb_df $G/lab12_g7_msb_df_steps | tee "$OUT/wave12_vs_df.txt"
python3 kid/lab_compare.py "$OUT/wave12_vs_steps.json" $G/lab11_g7_msb_steps $G/lab12_g7_msb_df_steps | tee "$OUT/wave12_vs_steps.txt"
python3 kid/lab_compare.py "$OUT/wave12_vs_g7.json" $G/lab8_g7 $G/lab12_g7_msb_df_steps | tee "$OUT/wave12_vs_g7.txt"
