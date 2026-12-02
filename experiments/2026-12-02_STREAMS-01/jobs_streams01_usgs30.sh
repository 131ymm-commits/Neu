#!/bin/bash
# STREAMS-01, закономерность U (b > 1 у M ≥ 4,5 каталога USGS): b за 30 суток 03.12.2026–01.01.2027 (PREDICT-STREAMS-01.md; вес 0).
# Запуск — не раньше 04.01.2027 00:00 UTC (замок в score.py usgs30). Первым шагом — сверка хешей регистрации. Пишет только в $OUT.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-02_STREAMS-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_streams01_usgs30.sh"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3
step "хеши регистрации" python3 $E/score.py check $E/hashes_streams01.json
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"; } | tee "$OUT/machine.txt"
step "b за 30 суток" bash -o pipefail -c "python3 $E/score.py usgs30 2027-01-02 '$OUT/usgs30.json' | tee '$OUT/usgs30.log'"
step "оценка U" bash -o pipefail -c "python3 $E/score.py score_u gha_out/streams01_register2/registered.json '$OUT/usgs30.json' '$OUT/score_u.json' | tee '$OUT/score_u.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
