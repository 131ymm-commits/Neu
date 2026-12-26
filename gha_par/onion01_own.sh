#!/usr/bin/env bash
# ONION-01, пилот: свои строки без скопированных библиотек (план, §13). Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig > /dev/null
D=""; for d in onion01_build onion01_join1 onion01_join2; do [ -d "gha_out/$d" ] && D="$D gha_out/$d"; done; echo "папки:$D"
python3 -B "$E/bench/own.py" "$OUT/own.json" $D
