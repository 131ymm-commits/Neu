#!/bin/bash
# CHILD-03 (О6c): извлечение по архиву CHILD-01, CHILD-01R, CHILD-02 — доля решённых и завышение FIX по задачам (правило отбора RULES_BEFORE_DATA.md §2)
# и значения проверок CHILD-02 по сидам для мощности. Данные виденные: разведка для плана, вердиктов нет.
set -euo pipefail
OUT="$(realpath "$1")"; ROOT="$(pwd)"
E=experiments/2026-11-30_CHILD-03
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/design_stats.py experiments/2026-11-28_CHILD-01/runs.tar.gz experiments/2026-11-29_CHILD-01R/runs.tar.gz gha_out/child02_test_?/runs.tar.gz gha_out/child02_pilot_?/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/c01" "$W/c01r" "$W/c02" "$W/c02p"
tar xzf experiments/2026-11-28_CHILD-01/runs.tar.gz -C "$W/c01"; tar xzf experiments/2026-11-29_CHILD-01R/runs.tar.gz -C "$W/c01r"
for k in 0 1 2 3 4 5; do tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W/c02"; done
for k in 0 1 2 3; do tar xzf gha_out/child02_pilot_$k/runs.tar.gz -C "$W/c02p"; done
echo "файлов: CHILD-01 $(ls "$W/c01/runs" | wc -l), CHILD-01R $(ls "$W/c01r/runs" | wc -l), CHILD-02 тест $(ls "$W/c02/runs" | wc -l), CHILD-02 пилот $(ls "$W/c02p/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cp "$E/design_stats.py" "$W/"; cd "$W"
python3 design_stats.py "$OUT" c01_test="$W/c01/runs" c01r_test="$W/c01r/runs" c02_test="$W/c02/runs" c02_pilot="$W/c02p/runs" > "$OUT/design_stats.log" 2>&1 && c=0 || c=$?; echo "design_stats.py: код $c" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
