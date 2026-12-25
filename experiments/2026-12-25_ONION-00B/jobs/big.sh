#!/bin/bash
# ONION-00B на раннере: файлы длиннее 2 МБ и переезды из не-кода в код у программ разбора (DEVIATIONS.md, пункт 11). Вызов: big.sh <папка вывода> <номер части> <частей>
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$(cd "$(dirname "$0")/.." && pwd)"; G="$D/../../gha_out"
{ date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"; git --version; python3 --version; ( cd "$D" && sha256sum hist.py recount.py big.py ); } | tee "$OUT/machine.txt"
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/test_big.py"
python3 -u "$D/big.py" часть "$OUT" "$2" "$3" "$G"/onion00b_run_*/programs_*.json.xz
date -u +"конец: %FT%TZ"
