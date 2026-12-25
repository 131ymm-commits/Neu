#!/bin/bash
# ONION-00B: вопросы, заданные после данных (experiments/2026-12-25_ONION-00B, DEVIATIONS.md, пункт 10)
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; sha256sum "$D"/posthoc.py "$D"/analyze.py
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
O00B_MAIN=gha_out/onion00b_analysis/summary.json python3 "$D/posthoc.py" "$1" "$D/sample.json" gha_out/onion00b_run_*/programs_*.json.xz
date -u +"конец: %FT%TZ"
