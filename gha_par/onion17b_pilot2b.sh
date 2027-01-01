#!/usr/bin/env bash
# ONION-17B, вторая проба, шаг 3: те же модель и предел, numfmt с базой. Проверка цепочки, не сравнение. План — experiments/2026-12-31_ONION-17B/PILOT.md, «Вторая проба».
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=0.30; source experiments/2026-12-31_ONION-17B/stand/paid.sh
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
lead write "$OUT/runs" --on numfmt --arms kit --repeats 1 --limit 0.30 --cost 0.15 --calls 120 --threads 1 --pieces "$PWD/gha_out/onion17b_digest/base/kit"
date -u +%T
python3 "$E/stand/tally.py" room "$OUT/runs" --out "$OUT/room.json"
python3 "$E/stand/steps.py" "$K/kit" "$OUT/runs" "$OUT/steps.json" --pieces "$PWD/gha_out/onion17b_digest/base/kit"      # бесплатно: суд по плёнке, вместе с базой
date -u +%T
