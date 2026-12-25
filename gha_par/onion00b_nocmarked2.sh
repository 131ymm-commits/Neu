#!/bin/bash
# ONION-00B, дополнение после данных (DEVIATIONS.md, пункт 15): приложения Android без C и C++ и без помеченного читателями (повтор: у одной программы без C и C++ меньше 500 строк, ее пометка пропускается)
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; sha256sum "$D"/nocmarked.py "$D"/marked.py "$D"/analyze.py "$D"/blind/marks.json
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/nocmarked.py" "$1" "$D/blind/marks.json" "$D/noc.json" gha_out/onion00b_noc_[0-3]/programs_*.json.xz
date -u +"конец: %FT%TZ"
