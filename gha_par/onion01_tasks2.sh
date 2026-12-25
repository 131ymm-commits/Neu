#!/usr/bin/env bash
# ONION-01, задания на стыке: эталон на случаях автора, повторяемость, наивный стык, второй эталон (если есть), мутанты эталона. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
rm -rf "$OUT/sets"
bash "$E/bench/images.sh" libs orig
T=Y4,Y5,Y6; echo "папки: $T"
python3 -B "$E/bench/sets.py" "$OUT" --only "$T"
R="$(python3 -c "import json,sys; r=json.load(open('$OUT/report.json')); print(','.join(k for k,v in r.items() if 'ошибка' not in v))")"; echo "годны: $R"
[ -z "$R" ] || python3 -B "$E/bench/mutants.py" "$OUT" "$OUT" "$R" --n 12
# отдельно Y4-Y6: их вторые эталоны написаны после пуска onion01_tasks
