#!/usr/bin/env bash
# ONION-17B, проба: Haiku пишет семь утилит, которых нет в основном прогоне, с нуля и с обычными пакетами, по два раза. План — experiments/2026-12-31_ONION-17B/PILOT.md.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=1.5; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
lead write "$OUT/runs" --on учимся --arms scratch,crates --repeats 1,2 --limit 1.5 --threads 6
date -u +%T
python3 "$E/stand/tally.py" room "$OUT/runs" --out "$OUT/room.json"
