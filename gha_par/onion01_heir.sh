#!/usr/bin/env bash
# ONION-01, пилот: унаследована ли ошибка стыка от тела (план, §10). Просьбы - review/heir.json, написаны руками после чтения провалов. Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig > /dev/null
python3 -B "$E/bench/heir.py" "$E/review/heir.json" "$OUT/heir.json" gha_out/onion01_sets
