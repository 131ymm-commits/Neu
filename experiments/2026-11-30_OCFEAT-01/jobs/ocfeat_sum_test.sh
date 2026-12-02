#!/bin/bash
# OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: анализ теста — один раз, после всех 280 заданий извлечения и 3 повторов (PREREG-OCFEAT-01.md): сверка хешей регистрации (расхождение — СТОП), замок № 180, тесты на заглушках (0 провалов), сверка повторов детерминизма (несовпадение — СТОП до бутстрепа, совет 85), сборка 40 сред testF (7·m файлов, иначе СТОП), анализ П1, П2, П4 (B = 10000) с описательным совета 85. Сборка — в mktemp -d, в вывод не идёт.
# Файл создан make_jobs_f.py (процессор раннера, без ключей). Шаблон лежит в jobs/; запуск — копией в gha_par/ отдельным коммитом; первый шаг
# сверяет копию с шаблоном. Пишет только в $OUT (PREPROMPT ред. 4, §1); шаги с каналом — bash -o pipefail (ERRORS № 285).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCFEAT-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs/$(basename "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
step "сверка хешей" bash -o pipefail -c "python3 $E/prereg_hashes_f.py --verify | tee '$OUT/hashes.log'"
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "заданий теста: $(ls -d gha_out/ocfeat_test_*_T_X*_p3 2>/dev/null | wc -l) из 280, повторов: $(ls -d gha_out/ocfeat_rep_* 2>/dev/null | wc -l)"
  echo "sha256 ответов теста (по списку файлов): $(ls gha_out/ocfeat_test_*_T_X*_p3/answers_*.json 2>/dev/null | sort | xargs -r sha256sum | sha256sum | cut -c1-16)"
  echo "sha256 кода: $(sha256sum $E/ocfeat.py $E/ocfeat_extract.py | cut -c1-16 | tr '\n' ' ')"
} | tee "$OUT/machine.txt"
step "замок № 180" bash -o pipefail -c "python3 tools/test_raw_status.py | tee '$OUT/raw_status_test.log' | tail -1"
step "тесты на заглушках" bash -c "python3 $E/test_ocfeat.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log' && python3 $E/test_extract_f.py > '$OUT/tests_extract.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests_extract.log'"
step "повторы детерминизма (несовпадение — СТОП до бутстрепа)" bash -o pipefail -c "python3 $E/ocfeat_extract.py repcheck '$OUT/rep.json' | tee '$OUT/rep.log'"
step "сборка" bash -o pipefail -c "python3 $E/ocfeat_extract.py merge '$WORK/test' 40 'gha_out/ocfeat_test_*_T_X*_p3' | tee '$OUT/merge.log'"
step "анализ" bash -o pipefail -c "python3 $E/ocfeat.py test '$OUT/test.json' '$WORK/test' --work '$WORK' --boot 10000 --workers $CORES | tee '$OUT/test.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
