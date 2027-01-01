#!/bin/bash
# начало: пусто
# ONION-17B: вся цепочка на заглушках ещё раз: в onion17b_dry14 второе звено основного прогона упало — стенд взял total.py из папки старого стенда. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
date -u +%T
bash "$E/stand/image.sh" "$K/kit" порчи
date -u +%T; df -h / | tail -1
code=0; python3 "$E/stand/dry.py" "$K/kit" "$K/runs" > "$OUT/dry.txt" 2>&1 || code=$?
grep -E 'сошлось|СОШЛОСЬ|СБОЙ|СОРВАЛСЯ|ОСТАНОВКА|потрачено|свободно' "$OUT/dry.txt" || true
date -u +%T; df -h / | tail -1
python3 "$E/stand/peek.py" "$K"/runs/spy/*/talk.json.xz > "$OUT/spy.txt"
cp "$K"/runs/steps-*.json "$K/runs/test.json" "$OUT/"
date -u +%T
[ "$code" = 0 ]
