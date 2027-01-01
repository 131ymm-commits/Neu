#!/bin/bash
# начало: пусто
# ONION-17B: мощность плана и соперники — каким выйдет вердикт, если мир устроен так-то. Доли промахов простой ветви берутся из проб. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
date -u +%T
PROBE=$(mktemp -d)  # numfmt — из второй пробы, cprepro — из повтора: первую cprepro сорвал стенд
ln -s "$PWD/gha_out/onion17b_pilot2/runs/numfmt-crates-1" "$PWD/gha_out/onion17b_pilot3/runs/cprepro-crates-1" "$PROBE/"
PYTHONDONTWRITEBYTECODE=1 python3 experiments/2026-12-31_ONION-17B/stand/power.py 4000 "$PROBE" > "$OUT/power.txt"
cat "$OUT/power.txt"
date -u +%T
