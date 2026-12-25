#!/bin/bash
# ONION-00B, сверка после данных (DEVIATIONS.md, пункт 11): верхнее число с файлами длиннее 2 МБ и без переездов из не-кода в код
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; sha256sum "$D"/big.py "$D"/analyze.py gha_out/onion00b_big_?/big_*.json
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
mkdir -p "$1/части"; cp gha_out/onion00b_big_[0-5]/big_*.json "$1/части/"
python3 "$D/big.py" итог "$1" "$D/sample.json" "$1/части" gha_out/onion00b_run_*/programs_*.json.xz
rm -r "$1/части"; date -u +"конец: %FT%TZ"
