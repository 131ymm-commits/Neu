#!/bin/bash
# начало: пусто
# частей: 1
# СЛОН-01R: третий разбор после итогов, по второму чтению отчёта. Без ключа и без моделей, вердикта не меняет.
set -eo pipefail
OUT=$PWD/$1
E=experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
python3 $E/turn_posthoc3.py gha_out/elephant01r_main/check.json gha_out/elephant01r_posthoc5/posthoc.json gha_out/elephant01r_posthoc7/posthoc2.json "$OUT/posthoc3.json" > "$OUT/posthoc3.txt"
cat "$OUT/posthoc3.txt"
