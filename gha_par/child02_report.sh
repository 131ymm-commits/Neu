#!/bin/bash
# CHILD-02: таблицы отчёта из json анализа теста — report_tables.py (написан до результатов, коммит 92d24a7): ветвь правил §5 и исходы ставок §9 — кодом. Вторая редакция — по совету 55 (П1, П7).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-29_CHILD-02; A=gha_out/child02_test_analyze
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/report_tables.py $A/child02_results.json $A/recheck02.json $E/power02.json; } | tee "$OUT/machine.txt"
W=$(mktemp -d); cp "$E/report_tables.py" "$W/"; cd "$W"
python3 report_tables.py "$OLDPWD/$A/child02_results.json" "$OLDPWD/$A/recheck02.json" "$OLDPWD/$E/power02.json" "$OUT/report_tables.md" "$OUT/report_facts.json" > "$OUT/report_tables.log" 2>&1 && c=0 || c=$?
echo "report_tables.py: код $c" | tee -a "$OUT/steps.txt"; echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
