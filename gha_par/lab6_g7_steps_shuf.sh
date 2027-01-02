#!/bin/bash
# KIDLAB-01, волна 6: шаги как в Lean (слова автора 13.12.2026; docs/2026-12-13_kid_steps.md). Ветвь g7_steps_shuf.
# Пилотные сиды 100–109, 800 дней. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_steps_shuf 100 109 800 "$OUT"
