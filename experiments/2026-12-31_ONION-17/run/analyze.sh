#!/bin/bash
# Разбор основного прогона на раннере: правила — analyze.py, записаны до данных. analyze.sh ПАПКА_ИТОГА
set -eo pipefail
export PYTHONDONTWRITEBYTECODE=1
OUT=$PWD/$1; DATA=$PWD/gha_out; PROGRAM=$PWD/onion/targz
python3 -c 'import yaml' 2> /dev/null || pip install -q --break-system-packages pyyaml
cd experiments/2026-12-31_ONION-17/run
python3 test_analyze.py
python3 analyze.py "$PROGRAM" "$DATA" "$OUT/result.json" > "$OUT/analyze.txt"
python3 price.py "$PROGRAM" "$DATA/onion17_changes_1/signatures.json" "$OUT/price.json"
python3 expect.py "$OUT/result.json" "$DATA/onion17_edges/edges.json" | tee "$OUT/expect.txt"
python3 tables.py "$OUT/result.json" "$DATA/onion17_edges/edges.json" "$OUT/price.json" | tee "$OUT/tables.txt"
