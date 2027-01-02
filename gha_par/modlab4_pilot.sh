#!/bin/bash
# MODLAB-4, пилот (KIDLAB-01, 14.12.2026): длины обучения 1–13 вместо 1–7 — проверка объяснения «сколько раз цикл повторяется в длинах обучения».
# Сид 99 в тест не входит. 30 000 шагов. Три части: счётчик m 5–8 (проверка на длинах 14–28); a mod 7 и 13 от младшей цифры
# с входами none, phase, noise; a mod 7 и 13 от младшей и старшей цифры (проверка на 20 и 26 цифрах). Тест и ожидания — после пилота
# и после теста MODLAB-3: docs/2026-12-14_modlab2.md. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT/count" --steps 30000 --seeds 99-99 --mods 5,6,7,8 --count --tmax 13 --par 4
python3 kid/modlab.py "$OUT/count" --summary
python3 kid/modlab.py "$OUT/clock" --steps 30000 --seeds 99-99 --mods 7,13 --clocks none,phase,noise --tmax 13 --par 4
python3 kid/modlab.py "$OUT/clock" --summary
python3 kid/modlab.py "$OUT/order" --steps 30000 --seeds 99-99 --mods 7,13 --tmax 13 --par 4
python3 kid/modlab.py "$OUT/order" --summary
