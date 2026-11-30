#!/bin/bash
# CHILD-03 (О6c): после пилота — отбор задач по правилу (select_tasks.py), анализ пилота на отобранных задачах, мощность (power03.py → verdict_checks.json),
# сухой прогон пересчёта другим кодом и разбивка пилота по задачам для сверки с архивом. Счёт — в копии каталога опыта (№ 241).
set -euo pipefail
OUT="$(realpath "$1")"; ROOT="$(pwd)"
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/child03_analyze.py $E/child02_analyze.py $E/child01_analyze.py $E/secondary01r.py $E/stats01.py $E/child03.py $E/select_tasks.py $E/design_stats.py $E/power03.py $E/recheck03.py gha_out/child03_design/design_stats.json gha_out/child03_pilot_?/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/e"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3; do
  want=$(grep -o 'sha256 архива: [0-9a-f]*' gha_out/child03_pilot_$k/steps.txt | cut -d' ' -f3); have=$(sha256sum < gha_out/child03_pilot_$k/runs.tar.gz | cut -c1-64)
  [ "$want" = "$have" ] && echo "часть $k: сумма архива сошлась" | tee -a "$OUT/steps.txt" || { echo "часть $k: сумма архива НЕ сошлась" | tee -a "$OUT/steps.txt"; exit 1; }
  tar xzf gha_out/child03_pilot_$k/runs.tar.gz -C "$W"
done
echo "файлов прогона: $(ls "$W/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cd "$W/e"
python3 select_tasks.py "$ROOT/gha_out/child03_design/design_stats.json" "$W/runs" "$OUT" > "$OUT/select_tasks.log" 2>&1 && c0=0 || c0=$?; echo "select_tasks.py: код $c0 (3 — отобрано меньше трёх задач)" | tee -a "$OUT/steps.txt"
python3 design_stats.py "$OUT" c03_pilot="$W/runs" > "$OUT/design_stats_pilot.log" 2>&1 && mv "$OUT/design_stats.json" "$OUT/design_stats_pilot.json" && cx=0 || cx=$?; echo "design_stats.py на пилоте (разбивка по задачам): код $cx" | tee -a "$OUT/steps.txt"
[ "$c0" = 0 ] || { echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"; exit $c0; }
T0=$(date +%s); python3 child03_analyze.py pilot "$W/runs" "$OUT" "$OUT/tasks_selected.json" > "$OUT/pilot_analyze.log" 2>&1 && c=0 || c=$?; echo "child03_analyze.py pilot: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 power03.py "$OUT/pilot_cells.json" "$OUT" > "$OUT/power03.log" 2>&1 && c3=0 || c3=$?; echo "power03.py: код $c3, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 recheck03.py "$W/runs" "$OUT/pilot_results.json" "$OUT" > "$OUT/recheck03.log" 2>&1 && c4=0 || c4=$?; echo "recheck03.py (сухой прогон пересчёта на пилоте): код $c4" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c || cx || c3 || c4 ))
