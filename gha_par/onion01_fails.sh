#!/usr/bin/env bash
# ONION-01, пилот: провалы вблизи - сданный код на закрытых случаях, которые он не прошёл (для разбора руками, план, §10). Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig
D=""; for d in onion01_build onion01_join1 onion01_join2 onion01_sonnet onion01_sonnet2; do [ -d "gha_out/$d" ] && D="$D gha_out/$d"; done; echo "папки:$D"
python3 -B "$E/bench/fails.py" "$OUT/fails.json" gha_out/onion01_sets $D
