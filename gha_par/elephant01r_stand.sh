#!/usr/bin/env bash
# СЛОН-01R, сверка стенда: группа на десяти папках архива (2001–2010), запрос — как у Claude Code; в тот же предел пробы, 6 долларов на обе.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2027-01-01_ELEPHANT-01R/paid.sh
heads --plan стенд --limit 6 --hours 5
date -u +%T
python3 "$E/turn_stand.py" "$OUT/stand.json" "${DONE[@]}" "$OUT"
