#!/bin/bash
# ONION-05, после данных: куда делись куски, общие у клонов в октябре и ноябре (DEVIATIONS.md, п. 1). Бесплатно, чужой код только читается. Попытка 2: первая шла 75 минут и не уложилась бы в предел, поиск отпечатков переписан быстрее (ответы на заглушке те же).
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion05m"; B=experiments/2026-12-26_ONION-05/bench; mkdir -p "$W/test"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$B/moved.py" test "$W/test"
python3 -B "$B/moved.py" "$OUT" "$W/run"
