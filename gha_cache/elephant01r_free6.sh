#!/bin/bash
# начало: пусто
# частей: 2
# вместе: 2
# СЛОН-01R, числа для зафиксированного плана. Моделей нет. После независимого чтения: деньги считаются с неточностью средних цен, миров с малым
# выигрышем вдесятеро больше, добавлены мощность повтора по величине выигрыша, соперник «оборванные ответы стали верными» и сравнение двух мер «справки».
# Итоги платного задания печатаются после сверки вторым кодом. Анализ, второй код и проверки те же, что в elephant01r_free5.
# Часть 1 — мощность и деньги. Часть 2 — тело платного задания целиком на заглушке, вместе с настоящими тратами двух проб.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2027-01-01_ELEPHANT-01R
export PYTHONDONTWRITEBYTECODE=1
pip install -q "numpy==2.5.3" "scipy==1.18.1"
if [ "$2" = 1 ]; then
  python3 "$E/turn_power.py" 20000 76 200000 > "$OUT/power.txt" 2>&1 || { cat "$OUT/power.txt"; exit 1; }
  cat "$OUT/power.txt"
else
  DRY=$(mktemp -d); DONE=("$PWD/gha_out/elephant01r_pilot" "$PWD/gha_out/elephant01r_stand")
  CODE=0
  (OUT=$DRY/main RUNS=(); mkdir "$OUT"; heads() { python3 "$E/turn_run.py" "$OUT" "$@" --done "${DONE[@]}" --stub alone; }; source "$E/main.sh") > "$DRY/log.txt" 2>&1 || CODE=$?
  grep -vE 'отправлен пакет|получен пакет' "$DRY/log.txt" > "$OUT/dry_main.txt" || true
  cat "$OUT/dry_main.txt"
  [ "$CODE" = 0 ]
fi
