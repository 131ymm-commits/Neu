#!/bin/bash
# MODLAB-6, второй разбор пилота: тест «как случайный кандидат» по хвостам (ERRORS № 403), мощность P2 (probe_nll − final). Прежде — после проверки по трём линзам (docs/2026-12-14_modlab6.md): тесты правил, правды и мощности; сводка снимков;
# мощность моделированием тем же тестом, которым решается тест; правило w* и число сидов теста считает код (power.json).
# Пилот — gha_out/modlab6_pilot (сиды 90–99, код 168653a3, второго зонда в нём нет). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_modlab6.py
W=$(mktemp -d)
cp gha_out/modlab6_pilot/count8_lsb_t13_*.json "$W/"
test "$(ls "$W" | wc -l)" -eq 20
python3 kid/modlab.py "$W" --summary
python3 kid/modlab6_power.py "$W"
cp "$W/summary.json" "$W/summary.txt" "$W/power.json" "$OUT/"
