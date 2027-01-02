#!/usr/bin/env bash
# СЛОН-01R: бесплатный подбор имени папки вызова для справки — нейтральное, но той же длины в токенах, что в архиве (432). Денег не тратит.
set -euo pipefail
KEY="${ANTHROPIC_API_KEY:-}"; unset ANTHROPIC_API_KEY
[ -n "$KEY" ] || { echo "нет ключа"; exit 1; }
export PYTHONDONTWRITEBYTECODE=1
python3 -m pip install -q --disable-pip-version-check anthropic==2.25.0
B=/home/user
ANTHROPIC_API_KEY="$KEY" python3 experiments/2027-01-01_ELEPHANT-01R/turn_tokens.py --папки $B/new_heads/elephant01/work $B/our_heads/elephant01/work $B/old_heads/elephant01/work $B/two_heads/elephant01/work \
  $B/all_heads/elephant01/work $B/the_heads/elephant01/work $B/web_heads/elephant01/work $B/nue_heads/elephant01/work $B/abc_heads/elephant01/work $B/heads/elephant01/work $B/my_heads/elephant01/work
