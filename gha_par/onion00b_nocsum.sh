#!/bin/bash
# ONION-00B, дополнение после данных (DEVIATIONS.md, пункт 9): разбор приложений Android без файлов на C и C++
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; sha256sum "$D"/noc_study.py "$D"/analyze.py gha_out/onion00b_noc_?/programs_*.json.xz
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/noc_study.py" "$1" "$D/noc.json" gha_out/onion00b_noc_[0-3]/programs_*.json.xz
date -u +"конец: %FT%TZ"
