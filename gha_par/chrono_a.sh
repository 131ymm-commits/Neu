#!/bin/bash
# Волна chrono (KIDLAB-01; поиск апгрейдов 15.12, № 36; поручение автора 13.12: «Каждый день в 12-00 проводит поиск в интернете и анализ апгрейдов»):
# сиды 90–93, три ветви подряд на одной машине (база g7_msb_df, g7_msb_df_chrono, контроль g7_msb_df_chronoc), уроки матриц, 800 дней.
# Устройство и ожидания — docs/2026-12-15_kid_chrono.md, коммит регистрации 90e1fa1d2d2460dd84eb248df8a2a600e5ed9048 (до запуска). Разведка, не тест. Код сверяется с регистрацией.
set -euo pipefail
OUT="$(realpath "$1")"; REG=90e1fa1d2d2460dd84eb248df8a2a600e5ed9048
pip install -q numpy==2.5.5
export LAB_DAY=10000  # шагов в дне — как у пилота (по умолчанию в lab.py); пишется в revision.txt, разбор сверяет (находка 9 проверяющего)
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; echo "LAB_DAY $LAB_DAY"; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/lab.py kid/kid2.py kid/gru.py kid/tstat.py kid/chrono_read.py kid/test_matmul_tasks.py; do
  if git diff --quiet "$REG" -- "$f"; then echo "$f — как в регистрации $REG" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после регистрации — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_matmul_tasks.py | tee "$OUT/test_matmul_tasks.txt"
export KID_TASKS=matmul LAB_PAR=4
for b in base:g7_msb_df chrono:g7_msb_df_chrono chronoc:g7_msb_df_chronoc; do
  python3 kid/lab.py "${b#*:}" 90 93 800 "$OUT/${b%%:*}"
done
