#!/bin/bash
# ONION-00: вторая проба цепочки — те же 12 приложений (seed 1), добавлена мера «по имени» (PLAN.md, «После первой пробы»). В замер не входит.
set -euo pipefail
exec bash experiments/2026-12-25_ONION-00/jobs/onion00.sh "$1" 12 1
