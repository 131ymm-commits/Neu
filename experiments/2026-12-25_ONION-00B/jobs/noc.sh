#!/bin/bash
# ONION-00B на раннере, дополнение после данных: приложения Android из разбора без файлов на C и C++. Вызов: noc.sh <папка вывода> <номер части> <частей>
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"; D="$(cd "$(dirname "$0")/.." && pwd)"
{ date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"; git --version; python3 --version; ( cd "$D" && sha256sum hist.py run_shard.py run_noc.py noc.json ); } | tee "$OUT/machine.txt"
python3 "$D/test_noc.py"
python3 -u "$D/run_noc.py" "$OUT" "$D/noc.json" "$2" "$3" 280
date -u +"конец: %FT%TZ"
