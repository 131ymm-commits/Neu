#!/usr/bin/env bash
# ONION-01, пилот: только если Haiku в первом повторе не решила почти ничего (план, §8). Sonnet решает шесть заданий набора yaml одним переходником, по разу: по силам ли задания более сильной модели. О телах и о ветвях это не говорит ничего.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=4.8; source experiments/2026-12-25_ONION-01/jobs/paid.sh
python3 -B "$E/bench/rules.py" repeats gha_out/onion01_build/build gha_out/onion01_join1/join 2>&1 | grep -q "почти ничего не решено" || { echo "правило не велит"; exit 1; }
pilot join "$OUT/sonnet" --model sonnet --limit 4.80 --branches переходник --tasks Y1,Y2,Y3,Y4,Y5,Y6 --repeats 1 --threads 3
