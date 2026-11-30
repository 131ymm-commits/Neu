#!/bin/bash
# CHILD-02 (О6): анализ теста — один раз, при всех 1320 прогонах (PREREG-CHILD-02 §2). Регистрация — коммит c32646103766ae420cd86e2a1325fb0d9b41fe47.
# Суммы шести архивов → child02_analyze.py test → recheck02.py. Счёт — в копии каталога опыта (№ 241).
set -euo pipefail
OUT="$(realpath "$1")"; REG=c32646103766ae420cd86e2a1325fb0d9b41fe47
E=experiments/2026-11-29_CHILD-02
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  sha256sum $E/child02_analyze.py $E/child01_analyze.py $E/secondary01r.py $E/stats01.py $E/child02.py $E/recheck02.py gha_out/child02_test_?/runs.tar.gz; } | tee "$OUT/machine.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено (не подставлен хеш?)" | tee -a "$OUT/steps.txt"; exit 1; }
for f in child02_analyze.py child01_analyze.py secondary01r.py stats01.py child02.py recheck02.py; do
  if git diff --quiet "$REG" -- "$E/$f"; then echo "$f — как в регистрации" | tee -a "$OUT/steps.txt"; else echo "$f ИЗМЕНЁН после регистрации" | tee -a "$OUT/steps.txt"; exit 1; fi
done
W=$(mktemp -d); mkdir -p "$W/e"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3 4 5; do
  want=$(grep -o 'sha256 архива: [0-9a-f]*' gha_out/child02_test_$k/steps.txt | cut -d' ' -f3); have=$(sha256sum < gha_out/child02_test_$k/runs.tar.gz | cut -c1-64)
  [ "$want" = "$have" ] && echo "часть $k: сумма архива сошлась" | tee -a "$OUT/steps.txt" || { echo "часть $k: сумма архива НЕ сошлась" | tee -a "$OUT/steps.txt"; exit 1; }
  tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W"
done
echo "файлов прогона: $(ls "$W/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cd "$W/e"
T0=$(date +%s); python3 child02_analyze.py test "$W/runs" "$OUT" > "$OUT/test_analyze.log" 2>&1 && c=0 || c=$?; echo "child02_analyze.py test: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
python3 recheck02.py "$W/runs" "$OUT/child02_results.json" "$OUT" > "$OUT/recheck02.log" 2>&1 && c2=0 || c2=$?; echo "recheck02.py: код $c2" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c || c2 ))
