#!/bin/bash
# KIDLAB-01, волна 12 (14.12.2026): тройка msb + dreamfresh + steps — кандидат для телефона. Сиды 110–119 (пары с ветвями волны 11), 800 дней.
# Ожидания 12.1–12.7 и решение о телефоне записаны до прогона: docs/2026-12-14_kid_wave12.md (коммит bce551a5). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LAB_PAR=4
python3 kid/lab.py g7_msb_df_steps 110 119 800 "$OUT"
