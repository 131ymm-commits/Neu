#!/bin/bash
# ONION-06, этажи архива: сокращаются ли сами библиотеки между собой (план - experiments/2026-12-26_ONION-06/PLAN.md, «Дополнение»). Бесплатно.
# Чужой код только читается как текст: не собирается и не запускается. Сначала проверки на заглушках. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion06f"; F=experiments/2026-12-26_ONION-06/floors; mkdir -p "$W/test"; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5; free -g; nproc
python3 -B "$F/floors.py" test "$W/test" | tail -3
python3 -B "$F/floors.py" "$OUT" "$W/run"
