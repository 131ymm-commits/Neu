#!/bin/bash
# начало: пусто
# частей: 1
# СЛОН-01R: разбор после итогов, с пунктами 6–8 — одна голова, которая бросила считать, и связка. Без ключа и без моделей, вердикта не меняет.
set -eo pipefail
OUT=$PWD/$1
E=experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
python3 $E/turn_posthoc.py gha_out/elephant01r_main/check.json "$OUT/posthoc.json" > "$OUT/posthoc.txt"
cat "$OUT/posthoc.txt"
