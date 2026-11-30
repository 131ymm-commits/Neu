#!/bin/bash
# CHILD-03: анализ теста — один раз, при всех 1980 прогонах (PREREG-CHILD-03 §2). Регистрация — коммит fd79afa0b0b20d80ff50c5aab60c011bfa7af46d.
# Сверка кода с регистрацией → суммы десяти архивов → код прогонов против кода мира → блок А (child03a_analyze.py test) → блок Б (child03_analyze.py test) → пересчёт другим кодом. Счёт — в копии каталога (№ 241).
# Сводка «два опыта вместе» (описание): анализ берёт тест CHILD-02 из archive_cells.json (зарегистрирован), пересчёт — из сырых прогонов теста CHILD-02 (суммы шести архивов сверяются).
set -euo pipefail
OUT="$(realpath "$1")"; REG=fd79afa0b0b20d80ff50c5aab60c011bfa7af46d
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
FILES="job_lib.sh child03a_analyze.py child03_analyze.py child02_analyze.py child01_analyze.py secondary01r.py stats01.py child03.py child02.py evo01.py evo02.py evo03.py evo04.py truth.py recheck03.py recheck03a.py tasks_selected.json verdict_checks.json archive_cells.json"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  for f in $FILES; do sha256sum $E/$f; done; sha256sum gha_out/child03_test_?/runs.tar.gz gha_out/child02_test_?/runs.tar.gz; } | tee "$OUT/machine.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено (не подставлен хеш?)" | tee -a "$OUT/steps.txt"; exit 1; }
git diff --quiet "$REG" -- "$E/job_lib.sh" || { echo "job_lib.sh ИЗМЕНЁН после регистрации" | tee -a "$OUT/steps.txt"; exit 1; }
source "$E/job_lib.sh"
check_registered "$REG" "$E" $FILES || exit 1
W=$(mktemp -d); mkdir -p "$W/e" "$W/c2"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3 4 5; do
  want=$(grep -o 'sha256 архива: [0-9a-f]*' gha_out/child02_test_$k/steps.txt | cut -d' ' -f3); have=$(sha256sum < gha_out/child02_test_$k/runs.tar.gz | cut -c1-64)
  [ "$want" = "$have" ] && echo "тест CHILD-02, часть $k: сумма архива сошлась" | tee -a "$OUT/steps.txt" || { echo "тест CHILD-02, часть $k: сумма архива НЕ сошлась" | tee -a "$OUT/steps.txt"; exit 1; }
  tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W/c2"
done
for k in 0 1 2 3 4 5 6 7 8 9; do
  want=$(grep -o 'sha256 архива: [0-9a-f]*' gha_out/child03_test_$k/steps.txt | cut -d' ' -f3); have=$(sha256sum < gha_out/child03_test_$k/runs.tar.gz | cut -c1-64)
  [ "$want" = "$have" ] && echo "часть $k: сумма архива сошлась" | tee -a "$OUT/steps.txt" || { echo "часть $k: сумма архива НЕ сошлась" | tee -a "$OUT/steps.txt"; exit 1; }
  tar xzf gha_out/child03_test_$k/runs.tar.gz -C "$W"
done
echo "файлов прогона: $(ls "$W/runs" | wc -l); файлов теста CHILD-02: $(ls "$W/c2/runs" | wc -l)" | tee -a "$OUT/steps.txt"
check_runs_code "$W/runs" "$W/e" || exit 1
cd "$W/e"
T0=$(date +%s); python3 child03a_analyze.py test "$W/runs" "$OUT" > "$OUT/test_a.log" 2>&1 && c1=0 || c1=$?; echo "child03a_analyze.py test (блок А): код $c1, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
T0=$(date +%s); python3 child03_analyze.py test "$W/runs" "$OUT" > "$OUT/test_b.log" 2>&1 && c2=0 || c2=$?; echo "child03_analyze.py test (блок Б): код $c2, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 recheck03a.py "$W/runs" "$OUT/child03a_results.json" "$OUT" "$W/c2/runs" > "$OUT/recheck03a.log" 2>&1 && c3=0 || c3=$?; echo "recheck03a.py (блок А, со сводкой двух опытов): код $c3" | tee -a "$OUT/steps.txt"; tail -1 "$OUT/recheck03a.log" | tee -a "$OUT/steps.txt"
python3 recheck03.py "$W/runs" "$OUT/child03_results.json" "$OUT" > "$OUT/recheck03.log" 2>&1 && c4=0 || c4=$?; echo "recheck03.py (блок Б): код $c4" | tee -a "$OUT/steps.txt"; tail -1 "$OUT/recheck03.log" | tee -a "$OUT/steps.txt"
print_sums "$OUT/child03a_results.json" "$OUT/child03_results.json" "$OUT/recheck03a.json" "$OUT/recheck03.json"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c1 || c2 || c3 || c4 ))
