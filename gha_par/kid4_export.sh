#!/bin/bash
# Мозг GRU + длины 1–7 (рост kid4_gru_len7_grow) -> json для телефона (apps/phone/index.html, SRC).
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 kid/export_phone2.py gha_out/kid4_gru_len7_grow/state "$OUT/brain.json"
