#!/bin/bash
# MIX-01 (разведка): весь мир сразу против школы по предметам; ветвь seqrep, 5 сидов, 200 тыс. шагов.
# Слова автора 21.12.2026: «да делай но запуск тоько на сторонних ресурсах не тоать токены»
set -euo pipefail
OUT=gha_out/mix01_seqrep; mkdir -p "$OUT"
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_TASKS=matmul NOAH_SUBJ=4
python3 experiments/2026-12-22_MIX-01/mix.py seqrep 200000 "$OUT/mix.json" 0,1,2,3,4 > "$OUT/log.txt"; grep "итог" "$OUT/log.txt"
