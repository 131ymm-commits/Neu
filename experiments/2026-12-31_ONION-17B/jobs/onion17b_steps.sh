#!/bin/bash
# частей: 12
# вместе: 12
# начало: пусто
# ONION-17B: что давала каждая часть денег — каждое состояние каждой программы судится заново. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1; PART=$2
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
{
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
python3 "$E/stand/steps.py" "$K/kit" "$OUT/steps_$PART.json" gha_out/onion17b_main/{first,first2,rest,rest2} --pieces "$PWD/gha_out/onion17b_digest/base/kit" --part "$PART/12"
date -u +%T
} 2>&1 | tee "$OUT/log_$PART.txt"
