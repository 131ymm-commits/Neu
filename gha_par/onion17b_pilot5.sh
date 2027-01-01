#!/usr/bin/env bash
# ONION-17B, пятая проба: cprepro с базой и новыми словами о ней. Кошелёк 5,7 цента, модели сказано об 11. Вопрос один: взяты ли куски. План — experiments/2026-12-31_ONION-17B/PILOT.md, «Пятая проба» и «Поправки после шестого чтения».
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.057; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
lead write "$OUT/runs" --on cprepro --arms kit --repeats 1 --limit 0.057 --cost 0.11 --calls 120 --threads 1 --pieces "$PWD/gha_out/onion17b_digest/base/kit"
date -u +%T
python3 "$E/stand/tally.py" room "$OUT/runs" --out "$OUT/room.json"
