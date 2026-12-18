#!/bin/bash
# NSFLOW-01 (разведка, без PREREG): «жидкость нейронов» на днях 1–13 школы; поле по дням 1–8, проверка на переходах 8→9 … 12→13.
# Слова автора 17.12.2026: «Попробуй здесь новье Стокса. Увидь с высоты поменяй масштаб», «Запустит как только сможеш».
set -euo pipefail
OUT=gha_out/nsflow01b; mkdir -p "$OUT"
pip install -q numpy==2.5.5
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 experiments/2026-12-17_NSFLOW-01/nsflow.py --selftest | tee "$OUT/selftest.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest.txt"
P=""; for d in 01 02 03 04 05 06 07 08 09 10 11 12 13; do s=gha_out/school_d$d/state; [ -f $s/state.npz ] || { echo "нет $s"; exit 1; }; P="$P $s"; done
python3 experiments/2026-12-17_NSFLOW-01/nsflow.py "$OUT/nsflow.json" 8 $P | tee "$OUT/log.txt"
