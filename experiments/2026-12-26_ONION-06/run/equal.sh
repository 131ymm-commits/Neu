#!/bin/bash
# Доказательства равенства настоящих функций клонов и отрицательные контроли. Внутри контейнера.
# Итог — строки «имя <таб> ждали <таб> вышло <таб> секунд» в /out/equal.tsv; тексты проверщика — рядом.
set -uo pipefail
export PATH=/work/bin:$PATH ANTT_CACHE_DIR=/work/antt-cache
P=/tmp/equal; rm -rf $P; cp -r /proba/equal $P; sed -i "s|@ANTT@|/rattle/antt|g" $P/antt-project.json; cd $P
: > /out/equal.tsv
one() {  # one ИМЯ ЖДАЛИ ФАЙЛ
  local t=$(date +%s) code=0
  timeout 1800 antt check "$3" > "/out/equal_$1.txt" 2>&1 || code=$?
  head -c 20000 "/out/equal_$1.txt" > /tmp/cut && cat /tmp/cut > "/out/equal_$1.txt"
  printf '%s\t%s\t%s\t%s\n' "$1" "$2" "$code" "$(($(date +%s) - t))" | tee -a /out/equal.tsv
}
for m in Ids Numbers Roman; do one $m 0 src/$m.antt; done
for f in broken/*.antt; do
  m=$(basename "$f" .antt); cp "$f" src/; echo "pub mod $m" >> src/Lib.antt; one "broken_$m" 1 src/$m.antt
done
