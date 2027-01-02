#!/usr/bin/env bash
# СЛОН-01R, проба: десять старых папок (1011–1020), все четыре ветви, пакетами; до 6 долларов. План — experiments/2027-01-01_ELEPHANT-01R/PLAN.md.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2027-01-01_ELEPHANT-01R/paid.sh
heads --plan пилот --limit 6 --hours 5
date -u +%T
python3 "$E/turn_analyze.py" пилот "$OUT/pilot.json" "${DONE[@]}" "$OUT"
