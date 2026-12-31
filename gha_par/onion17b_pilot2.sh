#!/usr/bin/env bash
# ONION-17B, вторая проба, шаг 1: Haiku пишет две программы MirrorCode, которых нет в проверке, с обычными пакетами, по одному разу. План — experiments/2026-12-31_ONION-17B/PILOT.md, «Вторая проба».
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.42; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
lead write "$OUT/runs" --on numfmt,cprepro --arms crates --repeats 1 --limit 0.42 --threads 2
date -u +%T
python3 "$E/stand/tally.py" room "$OUT/runs" --out "$OUT/room.json"
