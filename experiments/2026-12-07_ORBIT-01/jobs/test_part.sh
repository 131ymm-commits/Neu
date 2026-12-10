#!/bin/bash
# ORBIT-01: часть счёта теста. Вызов: bash jobs/test_part.sh <часть> <всего частей> <папка вывода>
# Первым шагом сверяет суммы sha256 замороженных файлов с frozen.json (записан в коммите регистрации):
# при любом расхождении счёт не идёт, код 1. Дальше — общая часть заданий счёта jobs/run_part.sh с этапом test.
# Пишет только в папку вывода.
set -euo pipefail
PART="$1"; K="$2"
OUT="$(realpath "$3")"
D=experiments/2026-12-07_ORBIT-01
python3 "$D/make_frozen.py" "$D/frozen.json" --check > "$OUT/frozen_check.txt" 2>&1 && c=0 || c=$?
# сумма самого списка регистрации: отчёт сверяет её с коммитом регистрации (список сверяет файлы, но не себя)
sha256sum "$D/frozen.json" >> "$OUT/frozen_check.txt" 2>&1 || true
cat "$OUT/frozen_check.txt"
echo "сверка замороженных файлов: код $c" | tee -a "$OUT/steps.txt"
if [ "$c" != 0 ]; then
  echo "счёт не идёт: файлы отличаются от зарегистрированных" | tee -a "$OUT/steps.txt"
  exit 1
fi
exec bash "$D/jobs/run_part.sh" test "$PART" "$K" "$OUT"
