#!/bin/bash
# OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: второй сухой прогон режима test целиком (после правок совета 85, до регистрации; первый — ocfeat_dry): синтетические answers_*.json размера теста (7 голов × m сред × 1100 задач); пустой вход, потеря головы, повтор среды и несовпадение повторов детерминизма — СТОП с кодом ≠ 0; детерминизм — два запуска; время анализа при m = 24 и 40 с новым описательным. «Длина» — настоящий архив OCDIV-02: пересчёт r_L и r_L′ тем же кодом. Рабочий каталог — mktemp -d.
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
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "заданий «длины» (обучение FEAT-L): $(ls -d gha_out/ocdiv2_test_*_L_X*_p3 | wc -l)"
  echo "sha256 кода: $(sha256sum $E/ocfeat.py $E/ocfeat_extract.py $E/dry_ocfeat.py | cut -c1-16 | tr '\n' ' ')"
} | tee "$OUT/machine.txt"
step "тесты на заглушках" bash -c "python3 $E/test_ocfeat.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log' && python3 $E/test_extract_f.py > '$OUT/tests_extract.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests_extract.log'"
step "сухой прогон" bash -o pipefail -c "python3 $E/dry_ocfeat.py all '$OUT/dry.json' --work '$WORK' --workers $CORES | tee '$OUT/dry.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
