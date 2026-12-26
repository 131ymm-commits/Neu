#!/bin/bash
# ONION-06, этажи: удвоения базы без случайного состава - две кучи пакетов порознь и вместе. Бесплатно; чужой код только читается. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion06h"; F=experiments/2026-12-26_ONION-06/floors; mkdir -p "$W"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$F/halves.py" test "$W/test"
python3 -B "$F/halves.py" "$OUT" "$W" 2>&1 | tee "$OUT/log.txt"
