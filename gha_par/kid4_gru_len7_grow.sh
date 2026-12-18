#!/bin/bash
# Ной-малыш на GRU и длинах 1–7 (KIDLAB-01: gru_len7 — 10-значные 0,959 против 0,436 у full; 5 цифр уже внутри обучения).
# Продолжение 13.12.2026 06:20 UTC: с дня 3451.
# учитель-бандит. Разработка, не опыт с вердиктом. Продолжается с gha_out/kid4_gru_len7_grow/state/. Телефону мозг GRU пока не по силам (JS — следующий шаг).
set -euo pipefail
OUT="$1"
pip install -q numpy
cd kid && KID_CELL=gru KID_LEN=7 python3 kid2.py 4000 "../$OUT" "../$OUT/state" $((300*60))
