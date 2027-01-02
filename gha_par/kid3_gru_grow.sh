#!/bin/bash
# Ной-малыш на GRU (лучший апгрейд KIDLAB-01 волны 2: перенос на 5 цифр 0,58 → 0,84, сумма цифр 0,11 → 0,62). Рост с нуля, 24 задачи,
# учитель-бандит. Разработка, не опыт с вердиктом. Продолжается с gha_out/kid3_gru_grow/state/. Телефону мозг GRU пока не по силам (JS — следующий шаг).
set -euo pipefail
OUT="$1"
pip install -q numpy
cd kid && KID_CELL=gru python3 kid2.py 4000 "../$OUT" "../$OUT/state" $((300*60))
