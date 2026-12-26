#!/bin/bash
# Контроль второй половины договора («не падает и заканчивается»), проба на стенде. Берётся u32_at из lightcraft, и вместо
# ответа «нет» она падает: срез по скобкам и unwrap. Без #![total] договор это допускает: «верен, если функция вернула ответ».
# С #![total] сборка обязана отказать.
set -uo pipefail
TO=${TO:-/out}; mkdir -p "$TO"
source /proba/run/bazel.sh; lay
source /proba/run/falling.sh
falling neu/clones_falls; falling neu/clones_falls_half
sed -i '/^#!\[total\]$/d' neu/clones_falls_half/src/lib.rt
diff neu/clones/src/numbers.rt neu/clones_falls/src/numbers.rt > "$TO/falls_changed.txt"
diff neu/clones_falls/src/lib.rt neu/clones_falls_half/src/lib.rt >> "$TO/falls_changed.txt"
for x in clones_falls_half clones_falls; do
  code=0; bz run "//neu/$x:clones.dev" < /dev/null > "/tmp/$x.txt" 2>&1 || code=$?
  { grep -vE '^(Loading|Analyzing|Computing|DEBUG|INFO)' "/tmp/$x.txt" | head -c 30000; echo "код $code"; } > "$TO/said_$x.txt"
done
