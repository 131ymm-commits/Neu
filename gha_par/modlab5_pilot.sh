#!/bin/bash
# MODLAB-5, пилот (KIDLAB-01, 14.12.2026): a mod 7 от младшей цифры, длины обучения 1–13, входы none, phase, weight, noise — как тест MODLAB-4,
# но 300 000 шагов вместо 100 000: в MODLAB-4 у phase и weight точность на 13 и 20 цифрах к концу ещё росла (docs/2026-12-14_modlab2.md, итоги MODLAB-4).
# Сид 99 в тест не входит. Пилот той же длины, что тест (урок ERRORS № 397); он же — замер времени на раннере. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 300000 --seeds 99-99 --mods 7 --clocks none,phase,weight,noise --tmax 13 --par 4
python3 kid/modlab.py "$OUT" --summary
