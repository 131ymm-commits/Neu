#!/bin/bash
# кеш: stage0
# Попытка 1. ONION-06: программы-«химеры» из списка ссылок, коротким путём — без доказательства договоров.
set -euo pipefail
OUT=$(realpath "$1"); source experiments/2026-12-26_ONION-06/run/machine.sh
inside /proba/run/antt.sh
JOBS=3 LIMIT=9000 inside /proba/run/programs.sh vector compare compare_broken anim vector_own anim_own
