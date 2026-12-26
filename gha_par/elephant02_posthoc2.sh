#!/bin/bash
# ELEPHANT-02: второй разбор (experiments/2026-12-25_ELEPHANT-02/posthoc2.py): вопросы придуманы после просмотра итога. Вердиктов не меняет. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
JOB="$(realpath gha_out/elephant02_analyze)"
python3 -m pip install -q numpy==2.5.3
cd experiments/2026-12-25_ELEPHANT-02
sha256sum posthoc2.py e2_analyze.py test/calls.jsonl* "$JOB/results.json" | tee "$OUT/versions.txt"
python3 posthoc2.py --runs test --seeds 3001-3060 --analysis "$JOB/results.json" --out "$OUT/posthoc2.json"
