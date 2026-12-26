#!/bin/bash
# ELEPHANT-02: третий разбор (experiments/2026-12-25_ELEPHANT-02/posthoc3.py): вопросы появились, когда писался отчёт. Вердиктов не меняет. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
JOB="$(realpath gha_out/elephant02_analyze)"
python3 -m pip install -q numpy==2.5.3
cd experiments/2026-12-25_ELEPHANT-02
sha256sum posthoc3.py e2_analyze.py test/calls.jsonl* "$JOB/results.json" | tee "$OUT/versions.txt"
python3 posthoc3.py --runs test --seeds 3001-3060 --analysis "$JOB/results.json" --out "$OUT/posthoc3.json"
