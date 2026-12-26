#!/bin/bash
# ONION-00B, ступень 1: списки программ-кандидатов из каталогов F-Droid и Homebrew, без истории правок (experiments/2026-12-25_ONION-00B). Вердикта нет.
# Третий прогон, 25.12.2026: в список вошли и снятые с каталога программы - их пропуск был отбором по исходу (REVIEW.md, код, № 14).
set -euo pipefail
unset ANTHROPIC_API_KEY
date -u +"начало: %FT%TZ"; echo "GITHUB_SHA=${GITHUB_SHA:-нет}"
python3 experiments/2026-12-25_ONION-00B/catalog.py "$1"
python3 experiments/2026-12-25_ONION-00B/make_sample.py "$1/candidates.json.gz" "$1"
date -u +"конец: %FT%TZ"
