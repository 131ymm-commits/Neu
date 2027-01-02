#!/bin/bash
# FMM-01, попытка: мощность одностороннего точного теста Фишера (полный перебор) для долей прогонов «лучший ≤ 47» — числа для PREREG.
# Слова автора: «хм умножение больших матриц. давай пробовать». План — experiments/2026-12-15_FMM-01/README.md, §6 «Попытка: план».
# Только расчёт: прогонов flip.c нет. Ключ API заданию не нужен и снимается.
set -euo pipefail
unset ANTHROPIC_API_KEY
OUT="$(realpath "$1")"
S=experiments/2026-12-15_FMM-01/power_attempt.py
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep -m1 'Model name' || true; python3 --version; echo "power_attempt.py: $(sha256sum "$S" | cut -c1-64), коммит $(git log -1 --format=%H -- "$S")"; } | tee "$OUT/revision.txt"
export PYTHONDONTWRITEBYTECODE=1
python3 "$S" "$OUT" | tee "$OUT/power.txt"
