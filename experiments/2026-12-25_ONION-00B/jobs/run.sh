#!/bin/bash
# ONION-00B на раннере: проверки, затем часть списка программ. Вызов: run.sh <папка вывода> <список.json> <номер части> <частей> [проба]
# Хранилища программ берутся голыми, читаются командами git и удаляются; ничего из них не исполняется. Ключ API заданию не нужен и снят.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$(cd "$(dirname "$0")/.." && pwd)"; LIST="$D/$2"; k="$3"; K="$4"; PILOT="${5:-}"
{ date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"; git --version; python3 --version; nproc; df -h /tmp | tail -1; ( cd "$D" && sha256sum ./*.py ./*.json PLAN.md ); } | tee "$OUT/machine.txt"
python3 -m pip install -q "numpy==2.5.3" 2>&1 | tail -1 || true
python3 "$D/test_hist.py"; python3 "$D/test_analyze.py"
if [ -n "$PILOT" ]; then python3 "$D/mutants.py" & M=$!; python3 "$D/coverage.py" "$OUT" 1000; wait $M; fi
python3 -u "$D/run_shard.py" "$OUT" "$LIST" "$k" "$K" 280
if [ -n "$PILOT" ]; then python3 "$D/look.py" "$OUT"/programs_*.json.xz; O00B_MIN_SET=3 O00B_MATES=2 python3 "$D/analyze.py" "$OUT" "$LIST" "$OUT"/programs_*.json.xz; python3 "$D/tables.py" "$OUT/summary.json" > "$OUT/tables.md"; fi
date -u +"конец: %FT%TZ"
