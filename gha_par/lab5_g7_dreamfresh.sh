#!/bin/bash
# KIDLAB-01, волна 5: понятия Идриса Шаха в малыше (слова автора 13.12.2026; docs/2026-12-13_kid_shah.md). Ветвь g7_dreamfresh.
# Пилотные сиды 100–109, 800 дней. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_dreamfresh 100 109 800 "$OUT"
