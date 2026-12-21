#!/bin/bash
# FOURIER-01 (разведка): «часы по модулю m» в состоянии малыша — дни 8, 12, 17, малыш и близнец.
# Слова автора 21.12.2026: «ты должен выявлять соответствия. Метематике которой учятся и весам которые получаются. Ищи новые соответствия.»
set -euo pipefail
OUT=gha_out/fourier01; mkdir -p "$OUT"
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 NOAH_SUBJ=4
python3 experiments/2026-12-21_FOURIER-01/fourier.py --selftest | tee "$OUT/selftest.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest.txt"
s=$(date +%s); python3 experiments/2026-12-21_FOURIER-01/fourier.py "$OUT/fourier.json" 08 12 17 | tee "$OUT/log.txt"; echo "время $(( $(date +%s) - s )) с" | tee -a "$OUT/log.txt"
