#!/bin/bash
# STREAMS-00, проба 2: объём GH Archive во времени (HEAD), события по часам за 3 суток, дневные счёта GitHub Search за 120 суток.
# В вывод — сводки и схемы, без самих записей (probe.py). Пишет только в $OUT (PREPROMPT ред. 4, §1).
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-02_STREAMS-00
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return $c; }
step "копия задания = шаблон" cmp "$0" "$E/jobs_stream_probe2.sh"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true; free -m | sed -n '2p'; df -h . | tail -1
  python3 --version; } | tee "$OUT/machine.txt"
step "проба объёма" bash -o pipefail -c "python3 $E/probe_volume.py '$OUT/volume.json' | tee '$OUT/volume.log'"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
