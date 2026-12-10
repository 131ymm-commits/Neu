#!/bin/bash
# OCSHUF-01: числа PREREG по пилоту 4 с согласованными сценариями арбитра (совместная вероятность повышения при δ₇ = δ₇′ = SESOI и
# при δ₇′ = SESOI − D_mean пилота). Код разбора (ocshuf.py) не менялся — хеш d43633135a9788ec, как у пилота 4; новый пилот не нужен.
# Шаги: тесты на заглушках (с проверкой оценки MEAN-SHUF₇ и двумя мутантами); числа. Пишет только в $OUT. Процессор раннера, без ключей.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-30_OCSHUF-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1 scikit-learn==1.9.1 threadpoolctl==3.8.0
python3 -c "import numpy, scipy, sklearn, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__, 'sklearn', sklearn.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true
  echo "sha256 ocshuf.py: $(sha256sum $E/ocshuf.py | cut -c1-16); код в pilot.json пилота 4: $(python3 -c "import json;print(json.load(open('gha_out/ocshuf_pilot4/pilot.json'))['code'])")"; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "тесты на заглушках" bash -c "python3 $E/test_ocshuf.py > '$OUT/tests.log' 2>&1 && grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "числа PREREG" bash -o pipefail -c "cd $E && python3 prereg_numbers_ocshuf.py ../../gha_out/ocshuf_pilot4/pilot.json ../2026-11-14_OCCOR-01/run/out ../2026-11-14_OCMIX-01/run/out '$OUT/numbers.json' --cores 4 | tee '$OUT/prereg_numbers.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
