#!/bin/bash
# KIDLAB-01, поиск апгрейдов 13.12 (docs/upgrades/2026-12-13_b.md): приманка длинами 8–9; база g7 с мерой 13 цифр. Ветвь g7_prime.
# Пилотные сиды 100–109, 800 дней. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_prime 100 109 800 "$OUT"
