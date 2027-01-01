#!/bin/bash
# частей: 2
# вместе: 2
# начало: пусто
# ONION-17B: оплаченные прогоны numfmt и cprepro проигрываются заново той же чередой команд и судятся состояние за состоянием. Видно, как счёт рос по мере трат; по этим кривым выбирается мера цены. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1; PART=$2
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
RUNS=(gha_out/onion17b_pilot2/runs/numfmt-crates-1 gha_out/onion17b_pilot3/runs/cprepro-crates-1)
K=$(mktemp -d)
{
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
python3 "$E/stand/replay.py" "$K/kit" "${RUNS[$((PART - 1))]}" "$OUT/runs"
date -u +%T
python3 "$E/stand/steps.py" "$K/kit" "$OUT/runs" "$OUT/steps_$PART.json"
date -u +%T
} 2>&1 | tee "$OUT/log_$PART.txt"
