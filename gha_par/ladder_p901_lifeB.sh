#!/bin/bash
# LADDER-01, пилот (15.12.2026; слова автора: «две серии, запускай пилот»): сид 901, часть «lifeB». План — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md, §6.
# Пилот — не тест: сиды 900–909 в тест не входят. Код сверяется с коммитом 1c7e97b0b395dbfbf1b6be3e0f6f4c9fba282d12; до счёта — самопроверки и проверки проверяющего (р2 № 1, 2).
set -euo pipefail
OUT="$(realpath "$1")"; CODE=1c7e97b0b395dbfbf1b6be3e0f6f4c9fba282d12
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/ladder.py kid/kid2.py kid/gru.py kid/tstat.py kid/ladder_read.py kid/test_ladder.py kid/test_ladder_wiring.py kid/test_ladder_read.py; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_ladder.py > "$OUT/test_ladder.txt"
python3 kid/test_ladder_wiring.py kid > "$OUT/test_ladder_wiring.txt"
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt"
python3 kid/test_ladder_read.py kid > "$OUT/test_ladder_read.txt"
python3 kid/ladder.py lifeB 901 "$OUT/lifeB.json" 1 4
