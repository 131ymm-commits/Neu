#!/bin/bash
# MODLAB-6, пилот (KIDLAB-01, 14.12.2026): счётчик mod 8, длины обучения 1–13, 100 000 шагов (как MODLAB-4), снимки раз в 1000 шагов
# (зонд 14–16 — свой поток чисел 7000 + m, мера 17–28 — наборы MODLAB-4), плечи wd 0 и 0,05 (развязанное затухание, как ветвь wd в kid/lab.py).
# Сиды 90–99 в тест не входят. Задачи пилота: динамика по шагам, время на раннере, разброс для мощности
# (правило CLAUDE.md «где архива нет — пилот не меньше чем на 10 сидах»). План — docs/2026-12-14_modlab6.md. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_modlab6.py
python3 kid/modlab.py "$OUT" --count --mods 8 --tmax 13 --steps 100000 --seeds 90-99 --ckpt 1000 --wd 0,0.05 --par 4
python3 kid/modlab.py "$OUT" --summary
python3 kid/modlab6_power.py "$OUT"
