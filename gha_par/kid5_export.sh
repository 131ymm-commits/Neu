#!/bin/bash
# Мозг kid5 (GRU, длины 1–7, чтение от старшей цифры, сон «новые числа», тень весов β 0,999; рост gha_par/kid5_msb_df_grow.sh) -> json для телефона.
# Веса: WEIGHTS=raw — сами веса; WEIGHTS=ema — тень (если волна 13 покажет, что тень не хуже по 10 цифрам и забыванию; docs/2026-12-14_kid_wave13.md).
# Перед телефоном: python3 kid/test_phone_js.py (сверка JS с Python, правда задач; ERRORS № 404).
# Запуск 2 (14.12.2026, вечер): после второго роста (run 49320274559, до дня 4784; незнание 0,010, самообман 0,000, «вне» 0,980 по журналу роста).
set -euo pipefail
OUT="$1"; WEIGHTS=raw
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
python3 kid/export_phone2.py gha_out/kid5_msb_df_grow/state "$OUT/brain.json" $([ "$WEIGHTS" = ema ] && echo --ema)
python3 -c "import json; b=json.load(open('$OUT/brain.json')); print('день', b['day'], 'урок', b['stage'], 'порядок', b.get('order'), 'сон', b.get('dreamfresh'), 'веса', b.get('weights'))"
