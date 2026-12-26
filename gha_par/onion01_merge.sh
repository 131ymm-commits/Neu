#!/usr/bin/env bash
# ONION-01, пилот, после данных: что делает общий читатель YAML с программами, которые расходятся насчёт слияния (<<). Просьбы - review/merge.json, написаны после чтения тел. Вызовов модели нет, ключ не нужен.
# Ждал до запуска, по чтению кода: cfn-flip в телах 1 и 2 примет слияние, хотя исходная отказывается; yamale в теле 3 откажется, хотя исходная принимает; в теле Sonnet все четыре программы ответят как исходные.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig > /dev/null
python3 -B "$E/bench/heir.py" "$E/review/merge.json" "$OUT/merge.json" gha_out/onion01_sets
