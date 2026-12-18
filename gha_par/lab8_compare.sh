#!/bin/bash
# KIDLAB-01: разбор волны 8 (повтор и разложение эмоций); волны 9 и 10 — заданием lab910_compare.
# План записан до прогона: docs/2026-12-14_kid_waves_5_7.md, § 4 (коммит 445d7c35). Разведка, без вердикта. kid/lab_compare.py.
# Добавлено после разбора волн 9–10 (§ 6): moral против moralrand для ожидания 10.4 — в таблице плана § 4 этой строки не было.
set -euo pipefail
OUT="$1"
pip install -q numpy
G=gha_out
python3 kid/lab_compare.py "$OUT/wave8.json" $G/lab8_g7 $G/lab8_g7_dreamfresh $G/lab8_g7_steps $G/lab8_g7_df_steps $G/lab8_g7_noemo $G/lab8_g7_nocurio $G/lab8_g7_nopain $G/lab8_g7_nomood | tee "$OUT/wave8.txt"
python3 kid/lab_compare.py "$OUT/wave8_vs_shuf.json" $G/lab8_g7_steps_shuf $G/lab8_g7_steps | tee "$OUT/wave8_vs_shuf.txt"
mrand="lab10_g7_hint_moralrand=$G/lab10_g7_hint_moralrand_a,$G/lab10_g7_hint_moralrand_b"
moral="lab10_g7_hint_moral=$G/lab10_g7_hint_moral_a,$G/lab10_g7_hint_moral_b"
python3 kid/lab_compare.py "$OUT/wave10_moral_vs_rand.json" "$mrand" "$moral" | tee "$OUT/wave10_moral_vs_rand.txt"
