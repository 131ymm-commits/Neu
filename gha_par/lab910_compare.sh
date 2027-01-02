#!/bin/bash
# KIDLAB-01: разбор волн 9 (порядок чтения) и 10 (мир с соблазном); волна 8 — отдельным заданием lab8_compare, когда придут все её части.
# План записан до прогона: docs/2026-12-14_kid_waves_5_7.md, § 4 (коммит 445d7c35). Разведка, без вердикта. kid/lab_compare.py.
set -euo pipefail
OUT="$1"
pip install -q numpy
G=gha_out
both="lab9_g7_both=$G/lab9_g7_both_a,$G/lab9_g7_both_b"
hint="lab10_g7_hint=$G/lab10_g7_hint_a,$G/lab10_g7_hint_b"
moral="lab10_g7_hint_moral=$G/lab10_g7_hint_moral_a,$G/lab10_g7_hint_moral_b"
mrand="lab10_g7_hint_moralrand=$G/lab10_g7_hint_moralrand_a,$G/lab10_g7_hint_moralrand_b"
python3 kid/lab_compare.py "$OUT/wave9.json" $G/lab5_g7 $G/lab9_g7_msb "$both" | tee "$OUT/wave9.txt"
python3 kid/lab_compare.py "$OUT/wave10.json" "$hint" "$moral" "$mrand" | tee "$OUT/wave10.txt"
python3 kid/lab_compare.py "$OUT/wave10_vs_g7.json" $G/lab5_g7 "$hint" | tee "$OUT/wave10_vs_g7.txt"
