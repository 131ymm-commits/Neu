#!/bin/bash
# STREAMS-01: сбор окна 03.12–09.12.2026 и оценка зарегистрированных предсказаний разведки (PREDICT-STREAMS-01.md; вес 0).
# Запуск — не раньше 12.12.2026 00:00 UTC (48 ч после окна; замок в score.py collect). Первым шагом — сверка хешей регистрации (hashes_streams01.json).
# Сбор — функциями explore.py: поиск GitHub, индекс Go, GH Archive, USGS, OSM; затем повтор окна подгонки 07.10–01.12 (дрейф).
# Только счёта и подгонки; логины, пути модулей, ники — не пишутся. Пишет только в $OUT (PREPROMPT ред. 4, §1).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-02_STREAMS-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_streams01_score.sh"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3
step "хеши регистрации" python3 $E/score.py check $E/hashes_streams01.json
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true
  python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"
  for f in explore.py score.py test_score.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step "проверки на заглушках" bash -o pipefail -c "python3 $E/test_score.py | tee '$OUT/tests.log'"
step "сбор окна" bash -o pipefail -c "python3 $E/score.py collect 2026-12-10 '$OUT' | tee '$OUT/collect.log'"
step "оценка" bash -o pipefail -c "python3 $E/score.py score gha_out/streams01_register2/registered.json '$OUT' gha_out/streams01_explore2 gha_out/stream_probe2/volume.json '$OUT/score.json' | tee '$OUT/score.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
