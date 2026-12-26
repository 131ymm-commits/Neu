#!/bin/bash
# ONION-00B на раннере: разбор всех частей замера и пересчёт главных чисел вторым кодом. Вызов: analysis.sh <папка вывода>
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$(cd "$(dirname "$0")/.." && pwd)"; P=("$D"/../../gha_out/onion00b_run_*/programs_*.json.xz)
{ date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"; python3 --version; ( cd "$D" && sha256sum ./*.py ./*.json PLAN.md ); sha256sum "${P[@]}"; } | tee "$OUT/machine.txt"
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
echo "частей: ${#P[@]} из 12"          # недостающие программы разбор посчитает сбоями
python3 "$D/test_analyze.py"
python3 "$D/analyze.py" "$OUT" "$D/sample.json" "${P[@]}"
python3 "$D/tables.py" "$OUT/summary.json" | tee "$OUT/tables.md"
python3 "$D/second.py" "$OUT/summary.json" "${P[@]}" "$D/sample.json"
date -u +"конец: %FT%TZ"
