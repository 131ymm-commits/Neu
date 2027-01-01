#!/bin/bash
# начало: пусто
# СЛОН-01R, бесплатная часть: проверки кода на заглушке, правда новых папок вторым способом, испорченные чтецы, мощность. Моделей нет.
set -eo pipefail
OUT=$PWD/$1
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3"
cd experiments/2027-01-01_ELEPHANT-01R
python3 test_turn.py > "$OUT/tests.txt" 2>&1 & TESTS=$!
python3 turn_power.py 4000 60 75 90 105 > "$OUT/power.txt" 2>&1 & POWER=$!
cd ../2026-12-25_ELEPHANT-01
WORLD='{"per_site": 20, "margin": [5, 40]}'
{
  for seeds in 1011-1020 5001-5090; do
    echo "== папки $seeds: правда из текста против правды мира"; python3 elephant_check.py --seeds $seeds --fills 44 --world "$WORLD"
    echo "доля папок, где чтец, не замечающий связей этого вида, называет не ту площадку"; python3 elephant_world.py mutants --seeds $seeds --fill 44
    echo "посторонние приметы лучшей площадки (случай — 1/6)"; python3 elephant_world.py cues --seeds $seeds --fill 44
  done
} > "$OUT/world.txt" 2>&1
wait $TESTS; wait $POWER
tail -n 30 "$OUT"/tests.txt "$OUT"/world.txt; cat "$OUT/power.txt"
