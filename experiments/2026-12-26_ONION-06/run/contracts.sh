#!/bin/bash
# Чистый прогон, внутри контейнера: обычная сборка, которая проверяет договоры. Правила чтения — PLAN.md, дополнение до данных.
# Итог в $TO: contracts.tsv (что собирали, код, секунд), answers.tsv (что ответили программы), steps_*.tsv (какие шаги
# сборки действительно шли), said_*.txt (что сказала сборка). Читает это run/read_contracts.py.
set -uo pipefail
TO=${TO:-/out}; mkdir -p "$TO"
source /proba/run/bazel.sh; lay
# Со стенда не берём ничего, кроме самого компилятора: папка сборки своя и пустая, каждое доказательство проверяется заново.
ROOT=/work/clean
bz() { timeout "${LIMIT:-1800}" /work/bin/bazel --output_user_root=$ROOT "$@"; }
away() { chmod -R u+w $ROOT 2> /dev/null; rm -rf $ROOT; }
away; rm -f "$TO"/*.tsv "$TO"/said_*.txt; : > "$TO/contracts.tsv"; : > "$TO/answers.tsv"

try() {                 # имя, цели…
  local name=$1 code=0 t; t=$(date +%s); shift
  bz build --subcommands "$@" < /dev/null > "/tmp/$name.txt" 2>&1 || code=$?
  # «SUBCOMMAND: # _library rule target //neu/base/ids:ids [action …, mnemonic: RattleTheorem]» → цель и шаг
  sed -nE 's/^SUBCOMMAND: # (.* )?(\/\/[^ ]+) \[action .*mnemonic: ([A-Za-z]+).*/\2\t\3/p' "/tmp/$name.txt" | grep "$(printf '\t')Rattle" | sort -u > "$TO/steps_$name.tsv"
  # убираю записи о командах и слова самого Bazel; остаётся то, что сказал компилятор
  awk '/^SUBCOMMAND: / {skip = 1; next} skip {if ($0 !~ /\\$/) skip = 0; next} {print}' "/tmp/$name.txt" \
    | grep -vE '^(Loading|Analyzing|Computing|DEBUG|Starting local|Use --|# Configuration|# Execution|# Runner|\[[0-9, /]+\]|INFO: (Analyzed|From|Elapsed|Found|Running|Build completed|[0-9]+ process))' | head -c 40000 > "$TO/said_$name.txt"
  printf '%s\t%s\t%s\t%s\n' "$name" "$code" $(($(date +%s) - t)) "$*" | tee -a "$TO/contracts.tsv"
}
ask() {                 # имя, программы…: запустить и записать ответ, размер и отпечаток
  local name=$1 p answer; shift
  for p in "$@"; do
    answer=0; timeout 60 "bazel-bin/neu/programs/$p/$p" < /dev/null || answer=$?
    printf '%s\t%s\t%s\t%s\t%s\n' "$name" "$p" "$answer" "$(stat -L -c %s "bazel-bin/neu/programs/$p/$p")" "$(sha256sum < "bazel-bin/neu/programs/$p/$p" | cut -c1-16)" | tee -a "$TO/answers.tsv"
  done
}
body() { sed -i "s/^BODY = .*/BODY = {\"ids\": \"$1\"}/" neu/bodies.bzl; grep -c "\"ids\": \"$1\"" neu/bodies.bzl > /dev/null || echo "замена не сделана: $1"; }
P="//neu/programs/vector:vector //neu/programs/anim:anim"

try core //library/core:core
body ids;             try table $P;       ask table vector anim
body ids_vectorcraft; try vectorcraft $P; ask vectorcraft vector anim
body ids_anicraft;    try anicraft $P;    ask anicraft vector anim
body ids;             try back $P
# контроль замены: меняем не тело, а договор (то же условие в другом порядке). Тогда проверка обязана дойти до самого верха
sed -i 's/(eqb b 46 || eqb b 95 || eqb b 45)/(eqb b 45 || eqb b 46 || eqb b 95)/' neu/base/ids/specs/Lib.antt
cmp -s neu/base/ids/specs/Lib.antt /proba/base/ids/specs/Lib.antt && echo "договор не изменён"
try contract $P
cp /proba/base/ids/specs/Lib.antt neu/base/ids/specs/Lib.antt
# настоящий текст клонов и программа, которая его зовёт
try clones //neu/clones:clones
try texts //neu/programs/texts:texts;     ask texts texts
# порча: все эти сборки обязаны отказать и назвать цель
try broken //neu/base/ids_broken:ids
cp -r neu/programs/vector neu/programs/vector41
sed -i 's/result ≡ 40/result ≡ 41/' neu/programs/vector41/src/main.rt
sed -i 's/status ≡ 40/status ≡ 41/' neu/programs/vector41/proofs/Guarantee.antt
diff -r neu/programs/vector neu/programs/vector41 > "$TO/said_what_41_changes.txt"
try wrong41 //neu/programs/vector41:vector
try off_by_one //neu/base/bytes_broken:bytes
try dialect //neu/clones_rust:clones_rust
# вторая половина договора: функция, которая вместо ответа «нет» падает или зависает. С #![total] — отказ, без неё — нет
source /proba/run/falling.sh
falling neu/clones_falls; half neu/clones_falls; spinning neu/clones_spins; half neu/clones_spins
for x in falls spins; do
  diff neu/clones/src/numbers.rt neu/clones_$x/src/numbers.rt > "$TO/said_what_$x.txt"
  try ${x}_half //neu/clones_${x}_half:clones
  try $x //neu/clones_$x:clones
done
# допущения без доказательства: ни одна сборка не должна была их просить, и списков их быть не должно
{ grep -o -h -E '\-\-axiom [^ ]+' /tmp/*.txt | sort | uniq -c; find -L bazel-bin/neu -name '*.axioms' 2> /dev/null; grep -rn 'axioms *=' neu --include=BUILD.bazel; } > "$TO/axioms.txt"
bz shutdown; away
