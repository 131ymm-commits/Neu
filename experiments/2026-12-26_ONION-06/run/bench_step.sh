#!/bin/bash
# Один круг стенда, внутри контейнера: выполняет просьбы из run/ask.txt. Итог — /out/round_NN.txt.
#   dev ЦЕЛЬ [слова]   быстрая проверка (.dev): печатает открытые цели, вердикта не даёт
#   build ЦЕЛИ         обычная сборка
#   answer ПРОГРАММА   запустить собранную программу и показать ответ
#   script СЦЕНАРИЙ    репетиция чистого прогона: показать всё, что он записал
set -uo pipefail
source /proba/run/bazel.sh; lay
OUT=/out/round_$1.txt; : > "$OUT"
while read -r what where rest; do
  case "$what" in dev|build|answer|script) ;; *) continue ;; esac
  t=$(date +%s) code=0
  case "$what" in
    dev) bz run "$where.dev" ${rest:+-- $rest} < /dev/null > /tmp/one.txt 2>&1 || code=$? ;;
    build) bz build $where $rest < /dev/null > /tmp/one.txt 2>&1 || code=$? ;;
    script) bz shutdown; TO=/tmp/try bash "/proba/run/$where" < /dev/null > /tmp/one.txt 2>&1 || code=$?
            for f in /tmp/try/*; do printf '\n~~~ %s\n' "${f##*/}"; cat "$f"; done >> /tmp/one.txt ;;
    answer) "bazel-bin/$where" < /dev/null > /tmp/one.txt 2>&1 || code=$? ;;
  esac
  { echo "=== $what $where $rest — код $code, $(($(date +%s) - t)) с"
    grep -vE '^(Loading|Analyzing|Computing main repo|DEBUG|INFO: (Analyzed|Found|Elapsed|Running command|Build completed|From|[0-9]+ process))' /tmp/one.txt | head -c 150000; echo; } >> "$OUT"
  [ $code != 124 ] || bz shutdown
done < /proba/run/ask.txt
echo "круг $1 закончен в $(date -u +%H:%M:%S) UTC" >> "$OUT"
