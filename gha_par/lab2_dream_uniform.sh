#!/bin/bash
# KIDLAB-01, волна 2: апгрейды из поиска (docs/2026-12-12_kid_upgrades.md; слова автора 12.12.2026 «Тотальный поиск апгрейдов в интернете.»).
# Ветвь dream_uniform. Любопытство — на своей выборке (утечка волны 1 исправлена). Пилотные сиды 100–109, 800 дней. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py dream_uniform 100 109 800 "$OUT"
