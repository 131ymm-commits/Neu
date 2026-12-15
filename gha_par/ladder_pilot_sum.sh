#!/bin/bash
# LADDER-01, сводка пилота (15.12.2026; слова автора: «две серии, запускай пилот»). План — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md, §6.
# Вход — json 30 заданий пилота (gha_out/ladder_p9{00..09}_{lifeA,lifeB,cause}/), сиды 900–909: в тест не входят.
# Код сводки сверяется с коммитом пилота 1c7e97b0; до счёта — самопроверки сводки (своя и проверяющего, р2 № 1) и тест белого списка.
set -euo pipefail
OUT="$(realpath "$1")"; CODE=1c7e97b0b395dbfbf1b6be3e0f6f4c9fba282d12
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/ladder_read.py kid/tstat.py kid/test_ladder_read.py tools/raw_status.py tools/test_raw_status.py; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 tools/test_raw_status.py > "$OUT/test_raw_status.txt" 2>&1
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt" 2>&1
python3 kid/test_ladder_read.py kid > "$OUT/test_ladder_read.txt" 2>&1
L=(); C=()
for s in $(seq 900 909); do
  for p in lifeA lifeB; do f="gha_out/ladder_p${s}_${p}/${p}.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; L+=("$f"); done
  f="gha_out/ladder_p${s}_cause/cause.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; C+=("$f")
done
echo "файлов: life ${#L[@]}, cause ${#C[@]}" | tee -a "$OUT/lock.txt"
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --json "$OUT/pilot_sum.json" > "$OUT/pilot_sum_stdout.txt"
echo "сводка: $OUT/pilot_sum.json"
