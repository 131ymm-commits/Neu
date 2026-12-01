#!/bin/bash
# CHILD-03: таблицы отчёта из json анализа теста — report_tables03.py (зарегистрирован в коммите fd79afa0b0b20d80ff50c5aab60c011bfa7af46d): ветви правил реестра §5 и исходы ставок §9 — кодом.
set -euo pipefail
OUT="$(realpath "$1")"; REG=fd79afa0b0b20d80ff50c5aab60c011bfa7af46d
E=experiments/2026-11-30_CHILD-03; A=gha_out/child03_test_analyze
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/report_tables03.py $E/bets.json $E/verdict_checks.json $A/child03a_results.json $A/child03_results.json $A/recheck03a.json $A/recheck03.json; } | tee "$OUT/machine.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee -a "$OUT/steps.txt"; exit 1; }
git diff --quiet "$REG" -- "$E/job_lib.sh" || { echo "job_lib.sh ИЗМЕНЁН после регистрации" | tee -a "$OUT/steps.txt"; exit 1; }
source "$E/job_lib.sh"
check_registered "$REG" "$E" job_lib.sh report_tables03.py bets.json verdict_checks.json || exit 1
check_sums "$A/steps.txt" "$A/child03a_results.json" "$A/child03_results.json" "$A/recheck03a.json" "$A/recheck03.json" || exit 1
W=$(mktemp -d); cp "$E/report_tables03.py" "$W/"; R="$(pwd)"; cd "$W"
python3 report_tables03.py "$R/$A/child03a_results.json" "$R/$A/child03_results.json" "$R/$A/recheck03a.json" "$R/$A/recheck03.json" "$R/$E/verdict_checks.json" "$R/$E/bets.json" "$OUT/report_tables.md" "$OUT/report_facts.json" > "$OUT/report_tables.log" 2>&1 && c=0 || c=$?
echo "report_tables03.py: код $c" | tee -a "$OUT/steps.txt"; tail -1 "$OUT/report_tables.log" | cut -c1-400 | tee -a "$OUT/steps.txt"; echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
