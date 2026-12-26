#!/bin/bash
# Чистый прогон, внутри контейнера: обычная сборка, которая проверяет договоры. Правила чтения — PLAN.md, дополнение до данных.
# Итог в /out: contracts.tsv (что собирали, код, секунд), answers.tsv (что ответили программы), steps_*.tsv (какие шаги
# сборки действительно шли), said_*.txt (что сказала сборка).
set -uo pipefail
source /proba/run/bazel.sh; lay
rm -f /out/*.tsv /out/said_*.txt; : > /out/contracts.tsv; : > /out/answers.tsv
# Стенд мог оставить готовые куски: убираю их, чтобы каждое доказательство проверялось здесь заново.
chmod -R u+w bazel-bin/neu 2> /dev/null; rm -rf bazel-bin/neu

try() {                 # имя, цели…
  local name=$1 code=0 t; t=$(date +%s); shift
  bz build --subcommands "$@" > "/tmp/$name.txt" 2>&1 || code=$?
  sed -n "s/^SUBCOMMAND: # \([^ ]*\) \[action .*mnemonic: \([A-Za-z]*\).*/\1\t\2/p" "/tmp/$name.txt" | grep -P '\tRattle' | sort | uniq > "/out/steps_$name.tsv"
  grep -vE '^(SUBCOMMAND|\(cd |  |Loading|Analyzing|DEBUG|INFO: (Analyzed|From|Elapsed))' "/tmp/$name.txt" | head -c 20000 > "/out/said_$name.txt"
  printf '%s\t%s\t%s\t%s\n' "$name" "$code" $(($(date +%s) - t)) "$*" | tee -a /out/contracts.tsv
}
ask() {                 # имя, программы…: запустить и записать ответ, размер и отпечаток
  local name=$1 p answer; shift
  for p in "$@"; do
    answer=0; timeout 60 "bazel-bin/neu/programs/$p/$p" || answer=$?
    printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$p" "$answer" "$(stat -L -c %s "bazel-bin/neu/programs/$p/$p")" "$(sha256sum < "bazel-bin/neu/programs/$p/$p" | cut -c1-16)" | tee -a /out/answers.tsv
  done
}
body() { sed -i "s/^BODY = .*/BODY = {\"ids\": \"$1\"}/" neu/bodies.bzl; grep -c "\"ids\": \"$1\"" neu/bodies.bzl > /dev/null; }
P="//neu/programs/vector:vector //neu/programs/anim:anim"

try core //library/core:core
body ids;             try table $P;       ask table vector anim
body ids_vectorcraft; try vectorcraft $P; ask vectorcraft vector anim
body ids_anicraft;    try anicraft $P;    ask anicraft vector anim
body ids
# настоящий текст клонов и программа, которая его зовёт
try clones //neu/clones:clones
try texts //neu/programs/texts:texts;     ask texts texts
# порча: обе сборки обязаны отказать и назвать цель
try broken //neu/base/ids_broken:ids
cp -r neu/programs/vector neu/programs/vector41
sed -i 's/result ≡ 40/result ≡ 41/' neu/programs/vector41/src/main.rt
sed -i 's/status ≡ 40/status ≡ 41/' neu/programs/vector41/proofs/Guarantee.antt
diff -r neu/programs/vector neu/programs/vector41 > /out/said_what_41_changes.txt
try wrong41 //neu/programs/vector41:vector
grep -il axiom /tmp/*.txt > /out/said_axioms.txt; find -L bazel-bin/neu -name '*axioms*' 2> /dev/null >> /out/said_axioms.txt
bz shutdown
