#!/bin/bash
# Ной-малыш kid6 (слова автора 14.12.2026, вечер: «давай новые уроки. давай растить дальше.»): мозг kid5 (день 4784, все 24 урока открыты)
# получает 5 новых уроков — умножение матриц (KID_TASKS=matmul: строка на столбец и 4 клетки 2×2, как MATMUL-2) — и на входе в первый из них
# дорастает +90 новых нейронов (KID_GROW=24: H 90 → 180; kid/dup.py, split="fresh", как ветвь grow волны DUP: на матрицах R 0,597 против 0,386
# без роста, прежние навыки 0,896 против 0,858 — разведка, сиды 90–99, docs/2026-12-14_kid_dup.md). Близнец растёт так же.
# Разработка, не опыт с вердиктом. Первый запуск — с копии состояния kid5 (его папка не трогается), дальше — со своего состояния.
# Бюджет роста 170 минут — запас вдвое до предела шага 340 минут. Сводка — kid/kid6_read.py (база — kid5).
set -euo pipefail
OUT="$1"; ST="$OUT/state"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; grep -m1 'model name' /proc/cpuinfo || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
if [ ! -f "$ST/state.npz" ]; then mkdir -p "$ST"; cp gha_out/kid5_msb_df_grow/state/state.npz gha_out/kid5_msb_df_grow/state/meta.json "$ST/"; echo "старт с копии состояния kid5"; fi
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
(cd kid && python3 kid2.py 4000 "../$OUT" "../$ST" $((170*60)))
python3 kid/kid6_read.py gha_out/kid5_msb_df_grow/state "$ST" --json "$OUT/summary.json" | tee "$OUT/summary.txt"
