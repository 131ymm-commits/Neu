#!/bin/bash
# ELEPHANT-02: разбор после теста (experiments/2026-12-25_ELEPHANT-02/posthoc.py, код закоммичен до анализа — 88ae38c5). Вердиктов не меняет. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
python3 -m pip install -q numpy==2.5.3
cd experiments/2026-12-25_ELEPHANT-02
sha256sum posthoc.py e2_analyze.py test/calls.jsonl* | tee "$OUT/versions.txt"
python3 posthoc.py --runs test --seeds 3001-3060 --out "$OUT/posthoc.json"
