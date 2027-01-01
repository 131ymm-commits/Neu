#!/bin/bash
# начало: пусто
# ONION-17B: куда уходили деньги в пробах — по сохранённым разговорам. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1; export PYTHONDONTWRITEBYTECODE=1
python3 experiments/2026-12-31_ONION-17B/stand/where.py gha_out/onion17b_pilot/runs gha_out/onion17b_pilot2/runs gha_out/onion17b_pilot3/runs gha_out/onion17b_pilot2b/runs | tee "$OUT/where.txt"
