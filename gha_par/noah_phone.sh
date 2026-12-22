#!/bin/bash
# Шаблон выгрузки мозга школы Ноя на телефон (docs/school/README.md, §4–5). В gha_par/noah_phone.sh копируется только после ворот Г1–Г6
# учебного дня school_d04 (числа — сводка gha_out/school_d04/summary.json; раунд проверяющего и мои вердикты есть), с заменой school_d04, gha_out/school_d04 и 1.
# Веса — сами (WEIGHTS=raw, как у kid5 и kid6). Сверка JS с Python (Г5) идёт здесь же, до выгрузки: правда всех задач на длинах 1–13,
# ответы и градиент на 90 и 180 нейронах, день прежнего мозга бит в бит, и на самом выгружаемом мозге (--brain, README §8.9).
set -euo pipefail
OUT="$1"; ST=gha_out/school_d04/state
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; node --version; git rev-parse HEAD; } | tee "$OUT/revision.txt"
# Ворота второй редакции (README §8.1, поле gate_phone): опора — мозг, который сейчас на телефоне. gha_out/school_d04 — папка сводки с этим полем
# (с дня 2 — gha_out/school_d04; день 1 шёл со сводкой первой редакции — для него папка задания пересчёта gha_out/school_d01_v2).
python3 -c "import json; g=json.load(open('gha_out/school_d04/summary.json'))['gate_phone']; print('ворота второй редакции:', g['pass'], g['checks']); assert g['pass']"
# SCHOOL р2: сводка — того самого мозга, который выгружается (день и урок конца сводки = meta.json выгружаемого состояния)
python3 -c "import json; s=json.load(open('gha_out/school_d04/summary.json'))['end']; m=json.load(open('$ST/meta.json')); print('сводка: день', s['day'], 'урок', s['stage'], '; мозг: день', m['day'], 'урок', m['stage']); assert (s['day'], s['stage']) == (m['day'], m['stage']), 'сводка не того мозга'"
# Г6 (README §4) механически: этап «замысел» школы закрыт (раунд проверяющего и вердикты автора), и код, давший мозг (ревизия дня),
# и код, посчитавший ворота (ревизия сводки), совпадают по хешам файлов с кодом, который проверял раунд (hashes.txt в папках раундов
# SCHOOL). Иначе — новый раунд, затем выгрузка.
python3 tools/reviewer_track.py --stage SCHOOL замысел | tee "$OUT/g6_lock.txt"
# SCHOOL р2: мозг — итог всех учебных дней от kid6, а не одного последнего: хеши сверяются для каждого дня школы до school_d04 включительно
N=$(echo school_d04 | grep -oE '[0-9]+$')
for D in gha_out/school_d[0-9][0-9] gha_out/school_d04; do
  n=$(basename "$D" | grep -oE '^school_d[0-9]+$' | grep -oE '[0-9]+$' || true)
  if [ -n "$n" ] && [ "$((10#$n))" -gt "$((10#$N))" ]; then continue; fi
  REV=$(grep -E '^[0-9a-f]{40}$' "$D/revision.txt" | tail -1)
  for f in kid/noah.py kid/kid2.py kid/gru.py kid/dup.py kid/subjects.py kid/school_read.py; do
    h=$(git rev-parse "$REV:$f"); grep -qs "^$h $f\$" reviewer/rounds/*_SCHOOL_*/hashes.txt || { echo "Г6: $f ($h, ревизия $D) в раундах проверяющего не значится"; exit 1; }
  done
done
NOAH_SUBJ=1 python3 kid/test_phone_js.py --brain "$ST" | tee "$OUT/test_phone_js.txt"
python3 kid/export_phone2.py "$ST" "$OUT/brain.json"
python3 -c "import json; b=json.load(open('$OUT/brain.json')); print('день', b['day'], 'урок', b['stage'], 'нейронов', b['w']['Wo']['s'][0], 'входов', b['w']['Wz']['s'][0], 'порядок', b.get('order'), 'сон', b.get('dreamfresh'), 'веса', b.get('weights'))"
