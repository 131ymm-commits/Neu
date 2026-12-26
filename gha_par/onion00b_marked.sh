#!/bin/bash
# ONION-00B: запасной способ «без помеченного» - разбор без чужих и порождённых файлов, которые нашли слепые читатели (experiments/2026-12-25_ONION-00B/blind/marks.json)
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; sha256sum "$D"/marked.py "$D"/analyze.py "$D"/blind/marks.json
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/marked.py" "$1" "$D/blind/marks.json" "$D/sample.json" gha_out/onion00b_run_*/programs_*.json.xz
date -u +"конец: %FT%TZ"
