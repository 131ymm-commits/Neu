#!/usr/bin/env bash
# СЛОН-01R: бесплатная сверка входа — сколько токенов добавлял к поручениям Claude Code. Ответов модель не пишет, денег не тратит (только count_tokens).
set -euo pipefail
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0
date -u +%T
ANTHROPIC_API_KEY="$KEY" python3 experiments/2027-01-01_ELEPHANT-01R/turn_tokens.py gha_out/elephant01r_pilot
date -u +%T
