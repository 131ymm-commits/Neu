#!/bin/bash
# KIDLAB-01, волна 10 (14.12.2026): мир с соблазном, первая половина сидов. Ветвь g7_hint_moralrand, сиды 100–104, 800 дней.
# Ожидания и план разбора записаны до прогона: docs/2026-12-14_kid_waves_5_7.md, § 4 (коммит 445d7c35). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_hint_moralrand 100 104 800 "$OUT"
