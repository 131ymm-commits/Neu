#!/bin/bash
# Ной-малыш, мир 2 (цифры + рекуррентная сеть; слово автора 12.12.2026 «Ок» на переделку записи чисел).
# Разработка, не опыт с вердиктом: PREREG нет. Рост продолжается с gha_out/kid2_grow/state/ (kid/kid2.py).
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/kid2.py 3000 "$OUT" "$OUT/state" $((300*60))
