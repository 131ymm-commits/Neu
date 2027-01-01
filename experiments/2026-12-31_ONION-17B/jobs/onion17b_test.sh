#!/bin/bash
# начало: пусто
# ONION-17B: приговор по правилам PREREG и таблицы отчёта. Сначала счёт проверяет себя: слова плана против кода и придуманные опыты с известным ответом. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1 LC_COLLATE=C      # порядок папок суда: сначала первый суд, потом повторный
python3 "$E/stand/rules.py"
python3 "$E/stand/known.py" > "$OUT/known.txt"
RUNS=(gha_out/onion17b_main/{first,first2,rest,rest2})
DIGEST=$(python3 -c 'import json; print(json.load(open("gha_out/onion17b_digest/base/digest.json"))["потрачено"])')
python3 "$E/stand/tally.py" test "${RUNS[@]}" --digest "$DIGEST" --steps gha_out/onion17b_steps*/steps_*.json --out "$OUT/test.json"
python3 "$E/stand/tables.py" "$OUT/test.json" "${RUNS[@]}" > "$OUT/tables.md"
date -u +%T
