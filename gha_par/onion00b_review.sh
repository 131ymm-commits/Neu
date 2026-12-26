#!/bin/bash
# ONION-00B: пересчёты по замечаниям независимой проверки отчёта (REVIEW-REPORT.md). После данных; ответ правила не меняется
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$PWD/experiments/2026-12-25_ONION-00B"; G="$PWD/gha_out"
date -u +"начало: %FT%TZ"; sha256sum "$D"/review_checks.py "$D"/test_review_checks.py "$D"/analyze.py "$D"/marked.py "$D"/nolimit_study.py "$D"/blind/marks.json
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/test_review_checks.py"
python3 "$D/review_checks.py" "$OUT" "$G"
date -u +"конец: %FT%TZ"
