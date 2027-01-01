#!/bin/bash
# начало: пусто
# ONION-17B: мощность плана и соперники, последний раз до фиксации: двенадцать программ по 25 центов, рядом прежний план — семнадцать по 18. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1; export PYTHONDONTWRITEBYTECODE=1
date -u +%T
PROBE=$(mktemp -d)  # numfmt дважды; cprepro — из повтора: первую cprepro сорвал стенд
ln -s "$PWD/gha_out/onion17b_pilot2/runs/numfmt-crates-1" "$PWD/gha_out/onion17b_pilot3/runs/cprepro-crates-1" "$PWD/gha_out/onion17b_pilot2b/runs/numfmt-kit-1" "$PROBE/"
python3 experiments/2026-12-31_ONION-17B/stand/power.py 4000 "$PROBE" > "$OUT/power.txt"
cat "$OUT/power.txt"
date -u +%T
