#!/bin/bash
# ELEPHANT-02: пятый разбор (experiments/2026-12-25_ELEPHANT-02/posthoc5.py): уверенность по ответу на прямой вопрос «разрезаны ли связи?», порог — по пилоту.
# Вопрос придуман после просмотра итога. Вердиктов не меняет. Без голов и без ключа.
set -euo pipefail
OUT="$(realpath "$1")"
JOB="$(realpath gha_out/elephant02_analyze)"
python3 -m pip install -q numpy==2.5.3
cd experiments/2026-12-25_ELEPHANT-02
sha256sum posthoc5.py e2_analyze.py config.json pilot/calls.jsonl.gz test/calls.jsonl.gz "$JOB/results.json" | tee "$OUT/versions.txt"
python3 posthoc5.py --pilot pilot --runs test --seeds 3001-3060 --analysis "$JOB/results.json" --out "$OUT/posthoc5.json"
