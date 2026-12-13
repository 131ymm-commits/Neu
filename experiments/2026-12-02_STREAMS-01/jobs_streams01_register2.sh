#!/bin/bash
# STREAMS-01: регистрация предсказаний разведки, повтор после независимой проверки (T с нулём «рост встал 01.12», поправка на автокорреляцию, полнота данных, опора главной меры — 200 миров; вес 0; PREDICT-STREAMS-01.md). score.py register — по замороженным файлам разведки
# (коммит 07923673): сверка модели с predictions.json тем же кодом explore.py, базовые линии, заявленные закономерности, их проверяемость
# и мощность. Сеть не нужна. Сначала test_score.py (заглушки; при провале регистрация не идёт). Пишет только в $OUT (PREPROMPT ред. 4, §1).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-02_STREAMS-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_streams01_register2.sh"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true
  python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"
  for f in explore.py score.py test_score.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки на заглушках" bash -o pipefail -c "python3 $E/test_score.py | tee '$OUT/tests.log'"
step "регистрация" bash -o pipefail -c "python3 $E/score.py register gha_out/streams01_explore2 gha_out/stream_probe2/volume.json '$OUT/registered.json' | tee '$OUT/register.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
