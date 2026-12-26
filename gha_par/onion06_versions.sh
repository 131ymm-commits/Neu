#!/bin/bash
# ONION-06, этажи: строки лишних выпусков одних и тех же пакетов у 22 клонов. Бесплатно; чужой код только читается. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion06v"; F=experiments/2026-12-26_ONION-06/floors; mkdir -p "$W"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$F/versions.py" test
python3 -B "$F/versions.py" "$OUT" "$W"
