#!/usr/bin/env bash
# ONION-01, пилот: разбор и второй счёт по сырым записям (запуск 3: добавлены тело Sonnet и её стыки). Вызовов модели нет, ключ не нужен. Проба (onion01_micro) в разбор не входит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
python3 -B "$E/bench/test_bench.py" | tail -1; python3 -B "$E/bench/test_analyze.py" | tail -1
D=""; for d in onion01_build onion01_join1 onion01_join2 onion01_sonnet onion01_adapters onion01_sonnet2; do [ -d "gha_out/$d" ] && D="$D gha_out/$d"; done; echo "папки:$D"
python3 -B "$E/bench/analyze.py" "$OUT/pilot.json" $D > "$OUT/analyze.txt"
python3 -B "$E/bench/recount.py" "$OUT/pilot.json" $D
python3 -B "$E/bench/rules.py" repeats gha_out/onion01_build/build gha_out/onion01_join1/join || test $? = 3
