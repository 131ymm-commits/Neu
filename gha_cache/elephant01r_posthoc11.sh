#!/bin/bash
# начало: пусто
# частей: 1
# СЛОН-01R: четвёртый разбор после итогов, по третьему и четвёртому чтению отчёта; отчёт берёт этот прогон: в posthoc10 цена обмена записками занижена, а проверки «на остаток денег» нет. Без ключа и без моделей, вердикта не меняет.
set -eo pipefail
OUT=$PWD/$1
E=experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
python3 $E/turn_posthoc4.py gha_out/elephant01r_main/check.json "$OUT/posthoc4.json" > "$OUT/posthoc4.txt"
cat "$OUT/posthoc4.txt"
