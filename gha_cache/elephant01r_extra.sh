#!/bin/bash
# начало: пусто
# частей: 1
# СЛОН-01R: таблицы отчёта и три описания по готовому check.json платного прогона. Без ключа и без моделей.
set -eo pipefail
OUT=$PWD/$1
E=experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
sha256sum --quiet -c $E/registered.sha256 && echo "план и код те же, что зафиксированы"
CHECK=gha_out/elephant01r_main/check.json
python3 $E/turn_tables.py $CHECK gha_out/elephant01r_pilot gha_out/elephant01r_stand gha_out/elephant01r_main > "$OUT/tables.txt"
python3 $E/turn_extra.py $CHECK "$OUT/extra.json" > "$OUT/extra.txt"
cat "$OUT/tables.txt" "$OUT/extra.txt"
