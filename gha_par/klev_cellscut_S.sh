#!/bin/bash
# SOCIAL-2, лестница уровней (14.12.2026; слова автора: «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму»): ступень cellscut, бюджет S, сиды 0–11; оценка по пилоту ≈ 64 мин.
# Устройство и ожидания: L1–L10 — коммит 4e1b7c34, L11–L16 и поправки по проверке кода — коммит ccf256cc (до запуска); docs/2026-12-14_kid_social.md, раздел «SOCIAL-2». Разведка, не тест.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_levels.py | tee "$OUT/test_levels.txt"
python3 kid/levels_read.py --selftest | tee "$OUT/selftest.txt"
export LAB_PAR=4 SOC_EVERY=10000
python3 kid/levels.py cellscut S 0 11 "$OUT" 300000
