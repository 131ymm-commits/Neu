#!/bin/bash
# OCFEAT-01 «ОЦЕНЩИК-ПРИЗНАК-СДВИГА»: разбор архива до регистрации (DESIGN.md §10, Р1–Р5). Шаблон лежит в jobs/: запуск — копией
# в gha_par/ отдельным коммитом; первый шаг сверяет копию с шаблоном (cmp). Шаги: замок № 180; тесты на заглушках (0 провалов,
# иначе СТОП); разбор (ocfeat.py pilot_arch): «длина» — тест OCDIV-02 заново, сверка r_L и T, C POST-CV с analysis.json (расхождение
# больше 1e-9 — СТОП); 34 среды пятизначных «тысяч» DISTILL-05 (test7 и пилот 3), B = 2000 повторов на среду; r_T и r_T без одной
# среды; τ и s; мощность П1, П2, П4 при m = 24 и 40; выбор m; активность части Б; ожидания; r* по средам против кромок; время
# повтора; сверка с пилотом 2 OCDIV-02 (описательно). Сборки ответов — в рабочем каталоге mktemp -d, в вывод не идут; пишет только
# в $OUT (PREPROMPT ред. 4, §1). Шаги с каналом — bash -o pipefail (ERRORS № 285). Процессор раннера, без ключей.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCFEAT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
CORES=$(grep -c ^processor /proc/cpuinfo)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $CORES"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'
  echo "заданий: test7 $(ls -d gha_out/distill05_test_*_T_X*_p3 | wc -l), пилот 3 $(ls -d gha_out/distill05_p3_*_T_X*_p3 | wc -l), длина $(ls -d gha_out/ocdiv2_test_*_L_X*_p3 | wc -l)"
  echo "sha256 ответов (по списку файлов): $(ls gha_out/distill05_test_*_T_X*_p3/answers_*.json gha_out/distill05_p3_*_T_X*_p3/answers_*.json gha_out/ocdiv2_test_*_L_X*_p3/answers_*.json | sort | xargs sha256sum | sha256sum | cut -c1-16)"
  echo "sha256 эталонов: $(sha256sum gha_out/ocdiv2_sum_test/analysis.json gha_out/ocdiv2_sum_pilot2v2/pilot.json | cut -c1-16 | tr '\n' ' ')"
  echo "sha256 кода: $(sha256sum $E/ocfeat.py $E/test_ocfeat.py | cut -c1-16 | tr '\n' ' ')"; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs/$(basename "$0")"
step "замок № 180" bash -o pipefail -c "python3 tools/test_raw_status.py | tee '$OUT/raw_status_test.log' | tail -1"
step "тесты на заглушках" bash -c "python3 $E/test_ocfeat.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "разбор архива" bash -o pipefail -c "python3 $E/ocfeat.py pilot_arch '$OUT/pilot_arch.json' --work '$WORK' --boot 2000 --boot-len 1000 --workers $CORES | tee '$OUT/pilot_arch.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
