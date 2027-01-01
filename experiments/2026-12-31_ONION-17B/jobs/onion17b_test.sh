#!/bin/bash
# начало: пусто
# ONION-17B: приговор по правилам PREREG и таблицы отчёта. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
RUNS=(gha_out/onion17b_main/{first,first2,rest,rest2})
DIGEST=$(python3 -c 'import json; print(json.load(open("gha_out/onion17b_digest/base/digest.json"))["потрачено"])')
python3 "$E/stand/tally.py" test "${RUNS[@]}" --digest "$DIGEST" --steps gha_out/onion17b_steps*/steps_*.json --out "$OUT/test.json"
python3 "$E/stand/tables.py" "$OUT/test.json" "${RUNS[@]}" > "$OUT/tables.md"
date -u +%T
