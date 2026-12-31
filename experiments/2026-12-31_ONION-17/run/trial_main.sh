#!/bin/bash
# Основной прогон порч и его разбор — на игрушке, где ответ известен: та же программа, тот же вид строк.
set -eo pipefail
ulimit -v 6000000
for part in 1 2; do
  python3 -B /run17/mutants.py /run17/toy /run17/toy_items /scratch/part$part.jsonl $part 2
  rm -rf /scratch/program /scratch/items /scratch/saved
done
python3 -B /run17/trial_analyze.py /scratch/part1.jsonl /scratch/part2.jsonl 2>&1
