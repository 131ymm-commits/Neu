#!/bin/bash
# начало: пусто
# СЛОН-01R, бесплатная часть после второго чтения: проверки счётчика денег и анализа на заглушке, мощность с соперником «просьба только отучила бросать». Моделей нет.
set -eo pipefail
OUT=$PWD/$1
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3"
cd experiments/2027-01-01_ELEPHANT-01R
WAIT=()
python3 test_turn.py archive prompts order verdicts judge shown prices > "$OUT/tests_1.txt" 2>&1 & WAIT+=($!)
python3 test_turn.py sending > "$OUT/tests_2.txt" 2>&1 & WAIT+=($!)
python3 test_turn.py ledger > "$OUT/tests_3.txt" 2>&1 & WAIT+=($!)
python3 test_turn.py packs chain > "$OUT/tests_4.txt" 2>&1 & WAIT+=($!)
python3 turn_power.py 4000 70 84 94 > "$OUT/power.txt" 2>&1 & WAIT+=($!)
CODE=0; for ONE in "${WAIT[@]}"; do wait "$ONE" || CODE=$?; done
cat "$OUT"/tests_?.txt | grep -vE '^[0-9]{2}:[0-9]{2}:[0-9]{2} |^ответов ' > "$OUT/tests_short.txt" || true; rm "$OUT"/tests_?.txt
cat "$OUT/tests_short.txt" "$OUT/power.txt"
[ "$CODE" = 0 ]
