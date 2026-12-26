#!/bin/bash
# ONION-06, после данных: удвоения базы без самых крупных пакетов, чтобы две кучи были равны (DEVIATIONS.md, п. 4). Бесплатно, чужой код только читается. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion06he"; B=experiments/2026-12-26_ONION-06/floors; mkdir -p "$W/test"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$B/halves.py" test "$W/test"
python3 -B "$B/halves.py" "$OUT" "$W/run" ровно 2>&1 | tee "$OUT/log.txt"
