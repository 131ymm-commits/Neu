#!/bin/bash
# CHILD-02 (О6): тест, часть 3 из 6 (сиды 140–159, 1320 прогонов на 6 частей). Регистрация — коммит c32646103766ae420cd86e2a1325fb0d9b41fe47.
set -euo pipefail
OUT="$(realpath "$1")"; K=3; N=6; REG=c32646103766ae420cd86e2a1325fb0d9b41fe47
E=experiments/2026-11-29_CHILD-02
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"; sha256sum $E/child02.py $E/run_child02.py $E/evo01.py $E/evo02.py $E/evo03.py $E/truth.py; } | tee "$OUT/machine.txt"
git cat-file -e "$REG^{commit}" || { echo "нет коммита регистрации $REG — задание остановлено" | tee -a "$OUT/steps.txt"; exit 1; }; echo "коммит регистрации есть: $REG" | tee -a "$OUT/steps.txt"
for f in child02.py run_child02.py evo01.py evo02.py evo03.py truth.py; do
  if git diff --quiet "$REG" -- "$E/$f"; then echo "$f — как в регистрации" | tee -a "$OUT/steps.txt"; else echo "$f ИЗМЕНЁН после регистрации" | tee -a "$OUT/steps.txt"; exit 1; fi
done
W=$(mktemp -d); cp -r "$E/." "$W/"; cd "$W"
T0=$(date +%s); python3 run_child02.py test $K $N "$W/runs" > "$OUT/run.log" 2>&1 && c=0 || c=$?; echo "run_child02.py test $K $N: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
tar --sort=name --mtime='2026-11-29 00:00Z' --owner=0 --group=0 --numeric-owner -cf - runs | gzip -n > "$OUT/runs.tar.gz"
echo "файлов прогона: $(ls runs | wc -l); sha256 архива: $(sha256sum < "$OUT/runs.tar.gz" | cut -c1-64)" | tee -a "$OUT/steps.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
