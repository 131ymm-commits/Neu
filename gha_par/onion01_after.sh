#!/usr/bin/env bash
# ONION-01, пилот: счёты, придуманные после данных (bench/after.py; запуск 5: недостающие числа плана, сломанные соседи, под кого написан общий читатель YAML), и разбор провалов руками (review/by_hand.json), сверенный с записями. Вызовов модели нет, ключ не нужен.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
D=""; for d in onion01_build onion01_join1 onion01_join2 onion01_sonnet onion01_sonnet2; do [ -d "gha_out/$d" ] && D="$D gha_out/$d"; done; echo "папки:$D"
python3 -B "$E/bench/test_after.py"
python3 -B "$E/bench/after.py" "$OUT/after.json" gha_out/onion01_sets $D
