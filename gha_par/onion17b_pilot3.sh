#!/usr/bin/env bash
# ONION-17B, вторая проба, повтор cprepro на новом цикле: сводка вместо потери памяти, правило сдачи, лучшее состояние программы. План — experiments/2026-12-31_ONION-17B/PILOT.md, «Что показала вторая проба без базы».
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.30; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
lead write "$OUT/runs" --on cprepro --arms crates --repeats 1 --limit 0.30 --threads 1
date -u +%T
python3 "$E/stand/tally.py" room "$OUT/runs" --out "$OUT/room.json"
