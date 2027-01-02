#!/bin/bash
# начало: пусто
# частей: 3
# вместе: 3
# СЛОН-01R, последние бесплатные проверки перед фиксацией плана, на окончательном коде. Моделей нет. После четвёртого чтения: второй код сверяет
# ещё интервалы, пары, средние по ветвям и то, видна ли цепочка сама по себе; его вывод идёт в файл; деньги считают два длинных ответа архива по
# новому пределу; вес опоры — на наименьшем интересном выигрыше.
# Часть 1 — проверки счётчика, ворот и анализа на заглушке; мощность и деньги. Часть 2 — тело платного задания целиком на заглушке, вместе с
# настоящими тратами двух проб. Часть 3 — два кода анализа на придуманных исходах и порчи.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3" "scipy==1.18.1"
CODE=0
if [ "$2" = 1 ]; then
  WAIT=()
  cd "$E"
  python3 test_turn.py archive prompts bench order verdicts judge shown prices > "$OUT/tests_1.txt" 2>&1 & WAIT+=($!)
  python3 test_turn.py sending ledger packs chain > "$OUT/tests_2.txt" 2>&1 & WAIT+=($!)
  python3 test_turn.py stages > "$OUT/tests_3.txt" 2>&1 & WAIT+=($!)
  python3 turn_power.py 20000 76 200000 > "$OUT/power.txt" 2>&1 & WAIT+=($!)
  for ONE in "${WAIT[@]}"; do wait "$ONE" || CODE=$?; done
  cat "$OUT"/tests_?.txt | grep -vE '^[0-9]{2}:[0-9]{2}:[0-9]{2} |^ответов ' > "$OUT/tests.txt" || true; rm "$OUT"/tests_?.txt
  cat "$OUT/tests.txt" "$OUT/power.txt"
elif [ "$2" = 2 ]; then
  DRY=$(mktemp -d); DONE=("$PWD/gha_out/elephant01r_pilot" "$PWD/gha_out/elephant01r_stand")
  (OUT=$DRY/main RUNS=(); mkdir "$OUT"; heads() { python3 "$E/turn_run.py" "$OUT" "$@" --done "${DONE[@]}" --stub alone; }; source "$E/main.sh") > "$DRY/log.txt" 2>&1 || CODE=$?
  grep -vE 'отправлен пакет|получен пакет' "$DRY/log.txt" > "$OUT/dry_main.txt" || true
  cat "$OUT/dry_main.txt"
else
  python3 "$E/turn_worlds.py" 30 "$(mktemp -d)" 4000 > "$OUT/worlds.txt" 2>&1 || CODE=$?
  cat "$OUT/worlds.txt"
fi
[ "$CODE" = 0 ]
