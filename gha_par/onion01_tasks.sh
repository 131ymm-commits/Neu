#!/usr/bin/env bash
# ONION-01, задания на стыке: эталон на случаях автора, повторяемость, наивный стык, второй эталон (если есть), мутанты эталона. Денег не тратит.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
rm -rf "$OUT/sets"
bash "$E/bench/images.sh" libs orig
T="$(cd "$E/tasks" && ls -d */ | tr -d / | paste -sd,)"; echo "папки: $T"
python3 -B "$E/bench/sets.py" "$OUT" --only "$T"
R="$(python3 -c "import json,sys; r=json.load(open('$OUT/report.json')); print(','.join(k for k,v in r.items() if 'ошибка' not in v))")"; echo "годны: $R"
[ -z "$R" ] || python3 -B "$E/bench/mutants.py" "$OUT" "$OUT" "$R" --n 12
# первый запуск 25.12.2026: первые готовые задания, чтобы вернуть замечания авторам раньше
# второй запуск 25.12.2026: шесть готовых заданий
# третий запуск 25.12.2026: все двенадцать заданий и вторые эталоны
