#!/bin/bash
# MODLAB-3, пилот (KIDLAB-01, 14.12.2026): чистый счётчик — ответ = число цифр по модулю m (m = 2–6 — периоды счётчиков
# a mod 11, 37, 101, 41, 7/13 при чтении от младшей цифры). Обучение на длинах 1–7; проверка на длинах 1–16, вне обучения — 8–16.
# Сид 99 в тест не входит (тест — сиды 10–19). 30 000 шагов. Ожидания и план теста — после пилота: docs/2026-12-14_modlab2.md.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 30000 --seeds 99-99 --mods 2,3,4,5,6 --count --par 4
python3 kid/modlab.py "$OUT" --summary
