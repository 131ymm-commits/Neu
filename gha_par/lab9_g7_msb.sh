#!/bin/bash
# KIDLAB-01, волна 9 (14.12.2026): порядок чтения цифр. Ветвь g7_msb, сиды 100–109, 800 дней.
# Ожидания и план разбора записаны до прогона: docs/2026-12-14_kid_waves_5_7.md, § 4 (коммит 445d7c35). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_msb 100 109 800 "$OUT"
