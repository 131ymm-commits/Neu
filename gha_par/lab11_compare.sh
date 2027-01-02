#!/bin/bash
# KIDLAB-01: разбор волны 11 (повтор волн 9–10 на сидах 110–119; msb с лучшими механизмами).
# План записан до прогона: docs/2026-12-14_kid_wave11.md, «План разбора» (коммит 3e498194). Разведка, без вердикта. kid/lab_compare.py.
set -euo pipefail
OUT="$1"
pip install -q numpy
G=gha_out
python3 kid/lab_compare.py "$OUT/repro.json" $G/lab8_g7 $G/lab11_g7 --repro | tee "$OUT/repro.txt"
python3 kid/lab_compare.py "$OUT/wave11.json" $G/lab8_g7 $G/lab11_g7_msb $G/lab11_g7_msb_df $G/lab11_g7_msb_steps $G/lab11_g7_msb_steps_shuf $G/lab11_g7_hint | tee "$OUT/wave11.txt"
python3 kid/lab_compare.py "$OUT/wave11_vs_msb.json" $G/lab11_g7_msb $G/lab11_g7_msb_df $G/lab11_g7_msb_steps | tee "$OUT/wave11_vs_msb.txt"
python3 kid/lab_compare.py "$OUT/wave11_steps_vs_shuf.json" $G/lab11_g7_msb_steps_shuf $G/lab11_g7_msb_steps | tee "$OUT/wave11_steps_vs_shuf.txt"
python3 kid/lab_compare.py "$OUT/wave11_hint.json" $G/lab11_g7_hint $G/lab11_g7_hint_moral $G/lab11_g7_hint_moralrand | tee "$OUT/wave11_hint.txt"
python3 kid/lab_compare.py "$OUT/wave11_moral_vs_rand.json" $G/lab11_g7_hint_moralrand $G/lab11_g7_hint_moral | tee "$OUT/wave11_moral_vs_rand.txt"
