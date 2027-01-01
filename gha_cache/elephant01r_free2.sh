#!/bin/bash
# начало: пусто
# СЛОН-01R, бесплатная часть после проверки плана: проверки нового счётчика денег и анализа на заглушке, мощность с новым соперником. Моделей нет.
set -eo pipefail
OUT=$PWD/$1
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3"
cd experiments/2027-01-01_ELEPHANT-01R
python3 test_turn.py > "$OUT/tests.txt" 2>&1 & TESTS=$!
python3 turn_power.py 4000 70 84 94 > "$OUT/power.txt" 2>&1 & POWER=$!
CODE=0; wait $TESTS || CODE=$?; wait $POWER || CODE=$?
grep -vE '^[0-9]{2}:[0-9]{2}:[0-9]{2} |^ответов ' "$OUT/tests.txt" > "$OUT/tests_short.txt" || true; rm "$OUT/tests.txt"
cat "$OUT/tests_short.txt" "$OUT/power.txt"
[ "$CODE" = 0 ]
