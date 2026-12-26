#!/bin/bash
# Записи функций на AnTT против настоящих функций клонов на Rust: одни и те же входы, ответы обязаны совпасть.
# Испорченные файлы отличаются одним ответом, их проверщик обязан отвергнуть. Внутри контейнера; итог — /out/points.tsv.
set -uo pipefail
export PATH=/work/bin:$PATH ANTT_CACHE_DIR=/tmp/points-cache; mkdir -p $ANTT_CACHE_DIR
awk '/^fn main\(\)/ {exit} {print}' /proba/originals/originals.rs > /tmp/points.rs; cat /proba/points/main.rs >> /tmp/points.rs
rustc --edition 2021 -O -o /tmp/points /tmp/points.rs || exit 1
P=/tmp/points_project; mkdir $P; cp -r /proba/equal/src /proba/equal/antt-project.json $P/; sed -i "s|@ANTT@|/rattle/antt|g" $P/antt-project.json; cd $P
/tmp/points src | tee /out/points.txt; (cd src && sha256sum Points*.antt) | tee -a /out/points.txt
: > /out/points.tsv
for m in Ids Numbers Roman IdsBroken NumbersBroken RomanBroken; do
  case $m in *Broken) want=1;; *) want=0;; esac
  echo "pub mod Points$m" >> src/Lib.antt; t=$(date +%s) code=0
  timeout 1800 antt check src/Points$m.antt > /tmp/check.txt 2>&1 || code=$?
  { head -c 3000 /tmp/check.txt; echo; echo ...; tail -c 1500 /tmp/check.txt; } > /out/points_$m.txt
  printf '%s\t%s\t%s\t%s\n' "$m" $want $code $(($(date +%s) - t)) | tee -a /out/points.tsv
done
