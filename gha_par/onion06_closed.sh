#!/bin/bash
# ONION-06, после проверки отчёта: модель, где удвоения одинаковы по построению; растёт ли сбережение само собой при случайном делении (DEVIATIONS.md, п. 5). Бесплатно, чужого кода нет. Попытка 2: добавлен остаток базы в порядке появления.
set -euo pipefail
OUT="$PWD/$1"; B=experiments/2026-12-26_ONION-06/floors; export PYTHONHASHSEED=0
pip install -q numpy==2.5.5
python3 -B "$B/closed.py" test
python3 -B "$B/closed.py" "$OUT" 2>&1 | tee "$OUT/log.txt"
