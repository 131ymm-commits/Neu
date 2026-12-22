#!/bin/bash
# KIDLAB-01, волна 13 (14.12.2026): g7_msb с тенью весов (EMA 0,999) и снимком с тем же лагом — только для считывания в конце жизни.
# Сиды 110–119, 800 дней (как lab11_g7_msb: сырое считывание обязано совпасть бит в бит). Ожидания 13.0–13.5 — docs/2026-12-14_kid_wave13.md (коммит c6604ce7), до прогона.
set -euo pipefail
OUT="$1"
pip install -q numpy
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 LAB_PAR=4
python3 kid/lab.py g7_msb_ema 110 119 800 "$OUT"
