#!/bin/bash
# ONION-05: тот же счёт на шесть прошлых дат - как росли клоны и как общее переезжало в библиотеку. Бесплатно. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion05t"; B=experiments/2026-12-26_ONION-05/bench; mkdir -p "$W"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$B/dates.py" "$OUT" "$W"
