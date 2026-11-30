#!/bin/bash
# CHILD-03, блок А, пятая редакция задания: код после совета 81 (в общий файл child03_analyze.py добавлен описательный блок «верх шкалы»; код блока А не менялся).
# Порядок: 1) матрицы проверок по 30 сидам архива CHILD-02 (тест 140–159 и пилот 960–969) → archive_cells.json;
# 2) сухой прогон анализа на 20 сидах теста CHILD-02 — он должен повторить зарегистрированные числа child02_results.json (R1, H1, H2, H3, H4);
#    в том же вызове — сухой прогон сводки двух опытов: пилот CHILD-02 (10 сидов) плюс тест CHILD-02 (20 сидов);
# 3) мощность power03a.py (порог Ht 0,12 по поправке 2); 4) пересчёт другим кодом, включая сводку двух опытов из сырых прогонов пилота.
# Данные виденные: вердиктов здесь нет. Счёт — в копии каталога (№ 241).
set -euo pipefail
OUT="$(realpath "$1")"; ROOT="$(pwd)"
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/child03a_analyze.py $E/child03_analyze.py $E/child02_analyze.py $E/child01_analyze.py $E/secondary01r.py $E/stats01.py $E/power03a.py $E/recheck03a.py experiments/2026-11-29_CHILD-02/child02_results.json gha_out/child02_test_?/runs.tar.gz gha_out/child02_pilot_?/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/e" "$W/t" "$W/p" "$W/all"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3 4 5; do tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W/t"; tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W/all"; done
for k in 0 1 2 3; do tar xzf gha_out/child02_pilot_$k/runs.tar.gz -C "$W/p"; tar xzf gha_out/child02_pilot_$k/runs.tar.gz -C "$W/all"; done
echo "файлов: тест CHILD-02 $(ls "$W/t/runs" | wc -l), пилот CHILD-02 $(ls "$W/p/runs" | wc -l), вместе $(ls "$W/all/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cd "$W/e"
T0=$(date +%s); python3 child03a_analyze.py archive "$W/all/runs" "$OUT" > "$OUT/archive.log" 2>&1 && c3=0 || c3=$?; echo "child03a_analyze.py archive (матрицы по 30 сидам): код $c3, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 child03a_analyze.py archive_test "$W/t/runs" "$OUT" "$OUT/archive_cells.json" > "$OUT/archive_test.log" 2>&1 && c1=0 || c1=$?; echo "child03a_analyze.py archive_test (со сводкой двух опытов): код $c1, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 - "$OUT/archive_test_results.json" "$ROOT/experiments/2026-11-29_CHILD-02/child02_results.json" > "$OUT/regress_a.log" 2>&1 <<'PY' && c2=0 || c2=$?
import json, sys
a = json.load(open(sys.argv[1])); b = json.load(open(sys.argv[2])); bad = []
for k in ('R1_alt_dose_slope_with_RND', 'H1_truth_ALT50_minus_PAUSE50', 'H2_purge_PAUSE50_minus_ALT50', 'H3_pause_dose_slope', 'H4_exam_slope_minus_pause_slope'):
    for f in ('mean', 'ci95', 'p_predicted', 'p_opposite', 'seeds_positive', 'seeds_negative', 'tasks_positive', 'verdict', 'by_task'):
        if a[k].get(f) != b[k].get(f): bad.append((k, f, a[k].get(f), b[k].get(f)))
for k in ('D4a_room_share_PAUSE50_minus_ALT50', 'D5a_solved_ALT50_minus_PAUSE50', 'D8_pause_share_of_exam_effect_at_half', 'solved_share_T_ind', 'dose_curve_W_ind', 'tables'):
    if a[k] != b[k]: bad.append((k, 'весь блок'))
print('сверка блока А на тесте CHILD-02 с child02_results.json: расхождений', len(bad)); [print('  ', x) for x in bad]
sys.exit(1 if bad else 0)
PY
cat "$OUT/regress_a.log" | head -3 | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 power03a.py "$OUT/archive_cells.json" "$OUT" > "$OUT/power03a.log" 2>&1 && c4=0 || c4=$?; echo "power03a.py: код $c4, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 recheck03a.py "$W/t/runs" "$OUT/archive_test_results.json" "$OUT" "$W/p/runs" > "$OUT/recheck03a.log" 2>&1 && c5=0 || c5=$?; echo "recheck03a.py (сухой прогон пересчёта на архиве, со сводкой двух опытов): код $c5" | tee -a "$OUT/steps.txt"
tail -1 "$OUT/recheck03a.log" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c1 || c2 || c3 || c4 || c5 ))
