#!/bin/bash
# Школа Ноя, диагностика задачи 32 «цифра a в разряде (b mod 7)» (поиск апгрейдов 16.12.2026, № 48; docs/upgrades/2026-12-16.md).
# Разведка, без вердикта: малыша не учит, только читает состояния (kid/probe32.py). Ожидания Д1–Д6 и правило решения записаны до запуска
# (коммит b2f43b59: docs/upgrades/2026-12-16.md, tools/self_calibration.py).
# Состояния: мозг телефона (gha_out/kid6_grow/state), конец дня 1 (gha_out/school_d01/state), конец дня 2 (gha_out/school_d02/state).
# Для каждого — сырые веса, тень EMA (если есть) и необученная сеть той же формы (контроль пробника).
set -euo pipefail
OUT="$1"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 NOAH_SUBJ=1
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
date -u +"самопроверка с %H:%M:%S UTC"
python3 kid/probe32.py --selftest > "$OUT/selftest.txt" 2>&1 || { echo "самопроверка пробника не прошла"; cat "$OUT/selftest.txt"; exit 1; }
tail -1 "$OUT/selftest.txt"
date -u +"пробник с %H:%M:%S UTC"
python3 kid/probe32.py "$OUT/probe32.json" kid6=gha_out/kid6_grow/state d1=gha_out/school_d01/state d2=gha_out/school_d02/state | tee "$OUT/probe32.txt"
date -u +"конец %H:%M:%S UTC"
