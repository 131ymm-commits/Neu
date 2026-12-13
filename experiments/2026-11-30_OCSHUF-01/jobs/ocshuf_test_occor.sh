#!/bin/bash
# OCSHUF-01 «ПЕРЕМЕШАННЫЕ-ПАРЫ»: тест П1 — D₇ на тестовых ответах OCCOR-01 (PREREG-OCSHUF-01.md). Шаблон лежит в jobs/: пуш
# регистрации ничего не запускает; запуск — копией в gha_par/ отдельным коммитом. До счёта — сверка sha256 замороженных файлов
# (prereg_hashes_ocshuf.py --verify; расхождение — стоп; копия в gha_par/ сверяется с шаблоном — cmp) и тесты на заглушках
# (0 провалов, иначе стоп). Шаги с каналом — bash -o pipefail (проверка изменённого кода, п. 1). Разбор: B = 4000, R = 20,
# интервал M4, повторы пишутся частями с продолжением. Пишет только в $OUT (PREPROMPT ред. 4, §1). Процессор раннера, без ключей.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCSHUF-01
DATA=experiments/2026-11-14_OCCOR-01/run/out
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $CORES"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "sha256 входа: $(sha256sum "$DATA/answers.json" | cut -c1-16)"; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs/$(basename "$0")"
step "сверка хешей" bash -o pipefail -c "python3 $E/prereg_hashes_ocshuf.py --verify | tee '$OUT/hashes.log'"
step "тесты на заглушках" bash -c "python3 $E/test_ocshuf.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "разбор" bash -o pipefail -c "python3 $E/ocshuf.py $DATA '$OUT/test.json' --B 4000 --R 20 --workers $CORES --reps '$OUT/reps.jsonl' | tee '$OUT/test.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
