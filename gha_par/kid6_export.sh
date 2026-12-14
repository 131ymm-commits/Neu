#!/bin/bash
# Мозг kid6 (29 уроков: прежние 24 + умножение матриц; рост +90 новых нейронов, H 180; рост gha_par/kid6_grow.sh) -> json для телефона.
# Веса — сами (WEIGHTS=raw, как у kid5: тень по волне 13 на телефон не берётся). Телефон читает H из формы весов.
# Перед телефоном: python3 kid/test_phone_js.py (сверка JS с Python на 90 и 180 нейронах, правда 29 задач; ERRORS № 404).
set -euo pipefail
OUT="$1"; WEIGHTS=raw
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
python3 kid/export_phone2.py gha_out/kid6_grow/state "$OUT/brain.json" $([ "$WEIGHTS" = ema ] && echo --ema)
python3 -c "import json; b=json.load(open('$OUT/brain.json')); print('день', b['day'], 'урок', b['stage'], 'нейронов', b['w']['Wo']['s'][0], 'входов', b['w']['Wz']['s'][0], 'порядок', b.get('order'), 'сон', b.get('dreamfresh'), 'веса', b.get('weights'))"
