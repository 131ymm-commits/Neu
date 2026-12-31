#!/bin/bash
# Проверки задним числом: входы для порч, которых не заметил никто, первая попытка против повтора; и числа для слов отчёта. after.sh ПАПКА_ИТОГА
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; RUN=experiments/2026-12-31_ONION-17/run; W=$(mktemp -d); OLD=$(mktemp -d); NEW=$(mktemp -d)
for n in 1 2 3 4 5 6 7 8; do
  mkdir "$NEW/$n"; cp "gha_out/onion17_mutants_$n/mutants.jsonl" "$NEW/$n/"
  if [ "$n" != 8 ]; then mkdir "$OLD/$n"; git show "1a4c9410:gha_out/onion17_mutants_$n/mutants.jsonl" > "$OLD/$n/mutants.jsonl"; fi
done
python3 "$RUN/first_try.py" "$OLD" "$NEW" "$OUT/first_try.json" | tee "$OUT/first_try.txt"
cp -r onion/targz "$W/targz"; cat "$NEW"/*/mutants.jsonl > "$W/mutants.jsonl"; cp gha_out/onion17_analyze/result.json "$W/"
bash "$RUN/box.sh" blind_box.sh "$W" | tee "$OUT/blind.txt"
cp "$W/blind.json" "$OUT/"
python3 "$RUN/words.py" gha_out "$OUT/blind.json" "$OUT/words.json"
