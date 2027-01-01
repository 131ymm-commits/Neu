#!/usr/bin/env bash
# ONION-17B, база кусков: Sonnet разбирает пакеты и исходники утилит, машина принимает. План — experiments/2026-12-31_ONION-17B/PILOT.md, «Вторая проба и база кусков».
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=2.5; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit" порчи
date -u +%T
mkdir "$K/errors"  # на чём ошиблись без базы: numfmt из второй пробы, cprepro из повтора
cp -r gha_out/onion17b_pilot2/runs/numfmt-crates-1 gha_out/onion17b_pilot3/runs/cprepro-crates-1 "$K/errors/"
lead digest "$OUT/base" --errors "$K/errors" --limit 2.5
date -u +%T
