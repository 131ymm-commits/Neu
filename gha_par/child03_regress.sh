#!/bin/bash
# CHILD-03 (О6c): child03.py для прежних задач и ветвей должен давать побитово то же, что child02.py в архиве теста CHILD-02 (8 случаев; поля code и sec не сравниваются).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_CHILD-03
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/child03.py $E/regress03.py $E/controls03.py $E/evo01.py $E/evo02.py $E/evo03.py $E/evo04.py $E/truth.py gha_out/child02_test_?/runs.tar.gz; } | tee "$OUT/machine.txt"
W=$(mktemp -d); mkdir -p "$W/e" "$W/a" "$W/o"; cp -r "$E/." "$W/e/"
for k in 0 1 2 3 4 5; do tar xzf gha_out/child02_test_$k/runs.tar.gz -C "$W/a"; done; echo "файлов архива CHILD-02: $(ls "$W/a/runs" | wc -l)" | tee -a "$OUT/steps.txt"
cd "$W/e"; T0=$(date +%s); python3 regress03.py "$W/a/runs" "$W/o" > "$OUT/regress03.log" 2>&1 && c=0 || c=$?; echo "regress03.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cp "$W/o/regress03.json" "$OUT/" || echo "нет regress03.json" | tee -a "$OUT/steps.txt"
python3 controls03.py > "$OUT/controls03.log" 2>&1 && c2=0 || c2=$?; echo "controls03.py (контроли правды): код $c2" | tee -a "$OUT/steps.txt"; cp controls03.json "$OUT/" || true
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $(( c || c2 ))
