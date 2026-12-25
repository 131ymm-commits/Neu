#!/bin/bash
# ONION-00B, ступень 1: списки программ-кандидатов из каталогов F-Droid и Homebrew, без истории правок (experiments/2026-12-25_ONION-00B). Вердикта нет.
set -euo pipefail
unset ANTHROPIC_API_KEY
date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет}"
python3 experiments/2026-12-25_ONION-00B/catalog.py "$1"
date -u +"конец: %FT%TZ"
