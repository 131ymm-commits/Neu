#!/bin/bash
# начало: пусто
# ONION-17B после остановки: описание четырёх прогонов, приговора здесь нет. Куда ушли деньги; сколько было потрачено, когда программа впервые заработала; что модель делала с базой. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1 LC_COLLATE=C
K=$(mktemp -d)
{
date -u +%T
python3 "$E/stand/tally.py" used gha_out/onion17b_main/{first,first2} --least 2 || echo "код $?"
python3 "$E/stand/tally.py" room gha_out/onion17b_main/{first,first2}
python3 "$E/stand/where.py" gha_out/onion17b_main/first | tee "$OUT/where.txt"
python3 "$E/stand/looked.py" gha_out/onion17b_digest/base/kit gha_out/onion17b_main/first "$OUT/looked.json"
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
python3 "$E/stand/steps.py" "$K/kit" "$OUT/steps.json" gha_out/onion17b_main/first --pieces "$PWD/gha_out/onion17b_digest/base/kit" --threads 4
date -u +%T
} 2>&1 | tee "$OUT/log.txt"
