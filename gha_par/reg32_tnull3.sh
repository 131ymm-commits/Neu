#!/bin/bash
# REG32-01, после раунда 3 проверяющего (16.12.2026): ложный уровень и мощность таблицы исходов пилота в её новом виде (строка 1 по пулу
# и без закрытия добавок, два уровня «помогает», встречная проверка «ускоряет», 3н, строки обеих λ, 10ч) — Монте-Карло и точный перебор,
# experiments/2026-12-16_REG32-01/table_null/table_null_mc.py. Не опыт: расчёт для README §5; числа README берутся из этого вывода.
set -euo pipefail
OUT="$1"
pip install -q numpy==2.5.5
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || { echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }
tail -1 "$OUT/selftest_read.txt"
date -u +"начало %H:%M:%S UTC"
python3 experiments/2026-12-16_REG32-01/table_null/table_null_mc.py 20000 | tee "$OUT/table_null_mc_r3.txt"
date -u +"конец %H:%M:%S UTC"
