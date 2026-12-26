#!/bin/bash
# ONION-00B, сверка после данных (DEVIATIONS.md, пункт 16): 166 программ заново без предела 2 МБ на файл и весь разбор с ними
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$PWD/experiments/2026-12-25_ONION-00B"; G="$PWD/gha_out"
{ date -u +"начало: %FT%TZ"; git --version; python3 --version; ( cd "$D" && sha256sum hist.py run_shard.py run_nolimit.py nolimit_study.py analyze.py nolimit.json ); } | tee "$OUT/machine.txt"
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/test_nolimit.py"
python3 -u "$D/run_nolimit.py" "$OUT" "$D/nolimit.json" 0 1 280
python3 "$D/nolimit_study.py" "$OUT" "$D/sample.json" "$OUT" "$G"/onion00b_run_*/programs_*.json.xz
date -u +"конец: %FT%TZ"
