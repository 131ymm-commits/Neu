#!/bin/bash
# MODLAB-6, тест, часть 3 из 5: счётчик mod 8, длины обучения 1–13, 100 000 шагов, снимки раз в 1000 шагов (зонд 14–16, второй зонд, мера 17–28),
# плечи wd 0 и w* = 0,05 (правило w* — код, gha_out/modlab6_power2/power.json). Сиды 140–159. Ожидания P1–P3 и D1–D6 записаны до прогона:
# docs/2026-12-14_modlab6.md, раздел «Тест: ожидания». Разбор — gha_par/modlab6_test_sum.sh после всех пяти частей.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
{ echo "revision $(git rev-parse HEAD)"; echo "nproc $(nproc)"; } | tee "$OUT/revision.txt"
python3 kid/test_modlab6.py
python3 kid/modlab.py "$OUT" --count --mods 8 --tmax 13 --steps 100000 --seeds 140-159 --ckpt 1000 --wd 0,0.05 --par 4
