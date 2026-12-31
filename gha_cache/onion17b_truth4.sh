#!/bin/bash
# начало: пусто
# ONION-17B: положительный контроль судьи, третья доборка. wren_cli, собранная на Debian 12. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
python3 "$E/stand/refs.py" truth "$K/kit" wren_cli "$OUT/truth.json"
date -u +%T
