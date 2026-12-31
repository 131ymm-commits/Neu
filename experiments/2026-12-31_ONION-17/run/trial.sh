#!/bin/bash
# Проба стенда на игрушке с заранее известными ответами.
set -eo pipefail
ulimit -v 6000000
patch --version | head -1; git --version
python3 -B /run17/trial.py 2>&1
rm -rf /scratch/program /scratch/items /scratch/saved
echo "== перемены на игрушке"
python3 -B /run17/trial_changes.py 2>&1
echo "== пересчёт порч на игрушке"
python3 -B /run17/trial_judges.py 2>&1
