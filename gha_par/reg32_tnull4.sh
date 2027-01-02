#!/bin/bash
# REG32-01, после раунда 4 проверяющего (16.12.2026, находка 3): «как читать» таблицу исходов пилота — ложная добавка по заданиям
# A, B, C условно по М1 своей опоры (B — по base2, C — по base3) и по М1 base, как в README §5, п. 2. Не опыт: расчёт для README;
# числа README берутся из этого вывода. Скрипт — копия автора файла проверяющего reading_r4.py (сверена с ним бит в бит при N 60);
# мир — thr() и world() из table_null_mc.py.
set -euo pipefail
OUT="$1"
pip install -q numpy==2.5.5
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || { echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }
tail -1 "$OUT/selftest_read.txt"
date -u +"начало %H:%M:%S UTC"
python3 experiments/2026-12-16_REG32-01/table_null/reading_by_ref.py 20000 | tee "$OUT/reading_by_ref.txt"
date -u +"конец %H:%M:%S UTC"
