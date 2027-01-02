#!/bin/bash
# начало: пусто
# частей: 1
# СЛОН-01R: второй разбор после итогов; к прежнему добавлены голосование одной головы и мелочи отчёта. Без ключа и без моделей, вердикта не меняет.
set -eo pipefail
OUT=$PWD/$1
E=experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
python3 $E/turn_posthoc2.py gha_out/elephant01r_main/check.json gha_out/elephant01r_posthoc5/posthoc.json "$OUT/posthoc2.json" > "$OUT/posthoc2.txt"
cat "$OUT/posthoc2.txt"
