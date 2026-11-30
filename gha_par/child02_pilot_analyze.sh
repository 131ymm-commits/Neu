#!/bin/bash
# CHILD-02 (О6): анализ пилота (сиды 960–969), сверка с архивом CHILD-01 и CHILD-01R, мощность H1–H4 — после четырёх частей пилота.
# Проверки с вердиктом записаны в child02_analyze.py до того, как увидены числа пилота (коммит a33c49d). Счёт — в копии каталога опыта (№ 241).
set -euo pipefail
OUT="$(realpath "$1")"; ROOT="$(pwd)"
E=experiments/2026-11-29_CHILD-02
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/child02_analyze.py $E/child01_analyze.py $E/secondary01r.py $E/stats01.py $E/child02.py $E/power02.py $E/pilot_vs_archive.py $E/recheck02.py gha_out/child02_pilot_?/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/e"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3; do
  want=$(grep -o 'sha256 архива: [0-9a-f]*' gha_out/child02_pilot_$k/steps.txt | cut -d' ' -f3); have=$(sha256sum < gha_out/child02_pilot_$k/runs.tar.gz | cut -c1-64)
  [ "$want" = "$have" ] && echo "часть $k: сумма архива сошлась" | tee -a "$OUT/steps.txt" || { echo "часть $k: сумма архива НЕ сошлась" | tee -a "$OUT/steps.txt"; exit 1; }
  tar xzf gha_out/child02_pilot_$k/runs.tar.gz -C "$W"
done
echo "файлов прогона: $(ls "$W/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cd "$W/e"
T0=$(date +%s); python3 child02_analyze.py pilot "$W/runs" "$OUT" > "$OUT/pilot_analyze.log" 2>&1 && c=0 || c=$?; echo "child02_analyze.py pilot: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 pilot_vs_archive.py "$OUT/pilot_results.json" "$ROOT/experiments/2026-11-28_CHILD-01/child01_results.json" "$ROOT/experiments/2026-11-29_CHILD-01R/child01_results.json" "$OUT" > "$OUT/pilot_vs_archive.log" 2>&1 && c2=0 || c2=$?; echo "pilot_vs_archive.py: код $c2" | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 power02.py "$OUT/pilot_cells.json" "$OUT" > "$OUT/power02.log" 2>&1 && c3=0 || c3=$?; echo "power02.py: код $c3, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 recheck02.py "$W/runs" "$OUT/pilot_results.json" "$OUT" > "$OUT/recheck02.log" 2>&1 && c4=0 || c4=$?; echo "recheck02.py (сухой прогон пересчёта на пилоте): код $c4" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c || c2 || c3 || c4 ))
