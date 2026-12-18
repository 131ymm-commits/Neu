#!/bin/bash
# KIDLAB-01, волна 8 (14.12.2026): повтор на новых сидах и разложение эмоций. Ветвь g7_steps_shuf, сиды 110–119, 800 дней.
# Ожидания и план разбора записаны до прогона: docs/2026-12-14_kid_waves_5_7.md, § 4 (коммит 445d7c35). Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/lab.py g7_steps_shuf 110 119 800 "$OUT"
