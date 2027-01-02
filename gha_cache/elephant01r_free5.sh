#!/bin/bash
# начало: пусто
# частей: 2
# вместе: 2
# СЛОН-01R, бесплатная часть перед фиксацией плана: шесть ветвей, две ступени, четыре проверки. Моделей нет.
# То же, что elephant01r_free4, на последней редакции кода: после free4 добавлена проверка «без справки», «справка» считается по точным итогам,
# мощность — по настоящим папкам архива, два кода сверяются ещё и на случайных таблицах.
# Часть 1 — проверки счётчика, ворот и анализа на заглушке; мощность и деньги; правда вторым способом на папках 5001–5076.
# Часть 2 — всё задание целиком на заглушке, 76 папок; два кода анализа на придуманных исходах и порчи.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3" "scipy==1.18.1"
WAIT=()
if [ "$2" = 1 ]; then
  cd "$E"
  python3 test_turn.py archive prompts bench order verdicts judge shown prices > "$OUT/tests_1.txt" 2>&1 & WAIT+=($!)
  python3 test_turn.py sending ledger > "$OUT/tests_2.txt" 2>&1 & WAIT+=($!)
  python3 test_turn.py packs chain > "$OUT/tests_3.txt" 2>&1 & WAIT+=($!)
  python3 test_turn.py stages > "$OUT/tests_4.txt" 2>&1 & WAIT+=($!)
  python3 turn_power.py 4000 72 76 80 > "$OUT/power.txt" 2>&1 & WAIT+=($!)
  (cd ../2026-12-25_ELEPHANT-01 && python3 elephant_check.py --seeds 5001-5076 --fills 44 --world '{"per_site": 20, "margin": [5, 40]}') > "$OUT/truth.txt" 2>&1 & WAIT+=($!)
else
  DRY=$(mktemp -d)
  (OUT=$DRY/main RUNS=(); mkdir "$OUT"; heads() { python3 "$E/turn_run.py" "$OUT" "$@" --stub alone; }; source "$E/main.sh") > "$DRY/log.txt" 2>&1 & WAIT+=($!)
  python3 "$E/turn_worlds.py" 30 "$(mktemp -d)" 4000 > "$OUT/worlds.txt" 2>&1 & WAIT+=($!)
fi
CODE=0; for ONE in "${WAIT[@]}"; do wait "$ONE" || CODE=$?; done
if [ "$2" = 1 ]; then
  cat "$OUT"/tests_?.txt | grep -vE '^[0-9]{2}:[0-9]{2}:[0-9]{2} |^ответов ' > "$OUT/tests.txt" || true; rm "$OUT"/tests_?.txt
  cat "$OUT/tests.txt" "$OUT/truth.txt" "$OUT/power.txt"
else
  grep -vE 'отправлен пакет|получен пакет' "$DRY/log.txt" > "$OUT/dry_main.txt" || true
  cat "$OUT/dry_main.txt" "$OUT/worlds.txt"
fi
[ "$CODE" = 0 ]
