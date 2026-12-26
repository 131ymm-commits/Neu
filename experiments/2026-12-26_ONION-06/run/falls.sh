#!/bin/bash
# Контроль второй половины договора («не падает и заканчивается»), проба на стенде. Берётся u32_at из lightcraft, и вместо
# ответа «нет» она падает или зависает. Без #![total] договор это допускает: «верен, если функция вернула ответ».
# С #![total] сборка обязана отказать.
set -uo pipefail
TO=${TO:-/out}; mkdir -p "$TO"
source /proba/run/bazel.sh; lay
source /proba/run/falling.sh
falling neu/clones_falls; spinning neu/clones_spins
for x in clones_falls clones_spins; do
  half neu/$x; diff neu/clones/src/numbers.rt neu/$x/src/numbers.rt > "$TO/changed_$x.txt"
  for y in ${x}_half $x; do
    code=0; bz run "//neu/$y:clones.dev" < /dev/null > "/tmp/$y.txt" 2>&1 || code=$?
    { grep -vE '^(Loading|Analyzing|Computing|DEBUG|INFO)' "/tmp/$y.txt" | head -c 30000; echo "код $code"; } > "$TO/said_$y.txt"
  done
done
