#!/bin/bash
# SOCIAL-3, пилот 1 из 4 (15.12.2026; слова автора: «Да, начинай опыт с партнёром»; вопрос — «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму»).
# Ветви: grow100 grow95 grow90 grow75; сид 12 (вне 0–11), полная длина: детство 100 000 шагов, новые уроки 300 000, проверка каждые 10 000; ветви по 4 одновременно.
# Зачем: учится ли детство, идут ли новые уроки, сохраняется ли функция в точке 0, время на раннере. Устройство — kid/partner.py; ожидания пишутся после пилота.
set -euo pipefail
OUT="$(realpath "$1")"; export OUT
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SOC_EVERY=10000
python3 kid/test_partner.py | tee "$OUT/test_partner.txt"
python3 kid/test_social.py | tee "$OUT/test_social.txt"
printf '%s\n' grow100 grow95 grow90 grow75 | xargs -P 4 -I{} sh -c 'python3 kid/partner.py {} 12 12 "$OUT" > "$OUT/{}.log" 2>&1 || echo "СБОЙ {}"'
python3 kid/partner_pilot.py "$OUT" | tee "$OUT/pilot.txt"
