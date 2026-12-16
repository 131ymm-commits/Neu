#!/bin/bash
# Шаблон выгрузки мозга школы Ноя на телефон (docs/school/README.md, §4–5). В gha_par/noah_phone.sh копируется только после ворот Г1–Г6
# учебного дня __DAY__ (числа — gha_out/__DAY__/summary.json; раунд проверяющего и мои вердикты есть), с заменой __DAY__ и __SUBJ__.
# Веса — сами (WEIGHTS=raw, как у kid5 и kid6). Сверка JS с Python (Г5) идёт здесь же, до выгрузки: правда всех задач на длинах 1–13,
# ответы и градиент на 90 и 180 нейронах, день прежнего мозга бит в бит.
set -euo pipefail
OUT="$1"; ST=gha_out/__DAY__/state
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; node --version; git rev-parse HEAD; } | tee "$OUT/revision.txt"
python3 -c "import json; g=json.load(open('gha_out/__DAY__/summary.json'))['gate']; print('ворота Г1–Г4:', g['pass']); assert g['pass']"
NOAH_SUBJ=__SUBJ__ python3 kid/test_phone_js.py | tee "$OUT/test_phone_js.txt"
python3 kid/export_phone2.py "$ST" "$OUT/brain.json"
python3 -c "import json; b=json.load(open('$OUT/brain.json')); print('день', b['day'], 'урок', b['stage'], 'нейронов', b['w']['Wo']['s'][0], 'входов', b['w']['Wz']['s'][0], 'порядок', b.get('order'), 'сон', b.get('dreamfresh'), 'веса', b.get('weights'))"
