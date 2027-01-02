#!/bin/bash
# MODLAB-3, тест (KIDLAB-01, 14.12.2026): чистый счётчик — ответ = число цифр по модулю m, m = 2–7 (7 — контроль: цикл в обучении не замыкается).
# Обучение на длинах 1–7; проверка на длинах 1–16, вне обучения — 8–16. Сиды 10–19, 100 000 шагов; 4 прогона параллельно.
# Ожидания и план записаны после пилота (gha_out/modlab3_pilot/) и до теста: docs/2026-12-14_modlab2.md (коммит 09bad572). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/modlab.py "$OUT" --steps 100000 --seeds 10-19 --mods 2,3,4,5,6,7 --count --par 4
python3 kid/modlab.py "$OUT" --summary
