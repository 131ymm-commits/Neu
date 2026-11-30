#!/bin/bash
# DISTILL-05: проверка кода на раннере после перехода на 24 среды (решение автора 29.11.2026): заглушки (контроли правил, смесь −100,
# зёрна бутстрепа — ERRORS № 239), свежесть 24 сред test7, код выхода сборки, замок констант PREREG по пилоту 2. Без ответов test7.
set -euo pipefail
OUT="$1"
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
E=experiments/2026-11-25_DISTILL-05
: > "$OUT/tests.log"
for t in $E/test_scales_d5.py $E/test_explore_d5.py; do
  echo "== $t" >> "$OUT/tests.log"
  python3 "$t" >> "$OUT/tests.log" 2>&1 || true
done
grep -E "^== |^✗|провалов" "$OUT/tests.log"
python3 $E/prereg_numbers_d5.py > "$OUT/prereg_numbers.log" 2>&1 && echo "замок констант: совпадает" || echo "замок констант: НЕ совпадает"
grep -E "Замок|выбора меры" "$OUT/prereg_numbers.log"
[ "$(grep -c '^провалов: 0 ' "$OUT/tests.log")" = "2" ]
grep -q "совпадают с правилами — True" "$OUT/prereg_numbers.log"
