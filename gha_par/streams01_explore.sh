#!/bin/bash
# STREAMS-01: разведка открытых потоков и предсказания на 7 суток вперёд (слово автора 02.12.2026). explore.py: GitHub Search по
# префиксам веток ИИ-агентов и ботам, индекс модулей Go, выборка минутных правок OSM, USGS (положительный контроль), размеры GH Archive.
# Только счёта и подгонки; логины, пути модулей, ники — не пишутся. Пишет только в $OUT (PREPROMPT ред. 4, §1).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-02_STREAMS-01
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_streams01_explore.sh"
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q numpy==2.5.3
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true
  python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)"
  echo "sha256 кода: $(sha256sum $E/explore.py | cut -c1-16)"; } | tee "$OUT/machine.txt"
step "разведка" bash -o pipefail -c "python3 $E/explore.py '$OUT' | tee '$OUT/explore.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
