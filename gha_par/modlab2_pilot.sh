#!/bin/bash
# MODLAB-2, пилот (KIDLAB-01, 14.12.2026): вход позиции для чтения от младшей цифры — проверка версии «трудность = период».
# Сид 99 в тест не входит (тест — сиды 10–19). 30 000 шагов, как пилот MODLAB; модули 7, 11, 13, 37, 41, 101;
# входы none (без позиции), phase (t mod p), weight (10^t mod m), noise (контроль: случайная метка той же ширины, что phase).
# Ожидания и план теста пишутся после пилота и до теста: docs/2026-12-14_modlab2.md. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 30000 --seeds 99-99 --mods 7,11,13,37,41,101 --clocks none,phase,weight,noise --par 4
python3 kid/modlab.py "$OUT" --summary
