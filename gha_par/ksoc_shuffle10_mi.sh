#!/bin/bash
# SOCIAL (14.12.2026; слова автора: «Может какие то механизмы социального взаимодействия моделей маленького Ноя между собой позволят создавать новые слои ЛЛМ? Тоесть посмотрим может появится новый социальный уровень?»): ветвь shuffle10_mi, сиды 0–11 (контроль после проверки кода агентом).
# Устройство и ожидания S1–S10 — docs/2026-12-14_kid_social.md, коммит 34cb2089; эта ветвь и ожидания S11, S12 — коммит 52bc49f1 (до запуска). Разведка, не тест.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_social.py | tee "$OUT/test_social.txt"
python3 kid/social_read.py --selftest | tee "$OUT/selftest.txt"
export LAB_PAR=4 SOC_EVERY=10000
python3 kid/social.py shuffle10_mi 0 11 "$OUT" 300000
