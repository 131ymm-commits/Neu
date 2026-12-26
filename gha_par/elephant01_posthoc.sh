#!/bin/bash
# ELEPHANT-01: пост-хок разбор теста (posthoc.py) на раннере GitHub Actions — без голов и без ключа. Придуман после просмотра итога; вердиктов не меняет.
set -euo pipefail
OUT="$(realpath "$1")"
cd experiments/2026-12-25_ELEPHANT-01
python3 -m pip install -q numpy==2.5.3
sha256sum posthoc.py ../../gha_out/elephant01_analyze/results.json test/calls.jsonl.gz | tee "$OUT/versions.txt"
# второй прогон: добавлен п. 6 — уверенность при равном заявленном отрыве; третий: п. 7 — проверка замечаний заседания 98
python3 posthoc.py --results ../../gha_out/elephant01_analyze/results.json --runs test --config config_test.json --out "$OUT/posthoc.json" | tee "$OUT/posthoc.txt"
