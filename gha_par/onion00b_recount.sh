#!/bin/bash
# ONION-00B: счёт истории у 200 программ замера заново, другим способом (experiments/2026-12-25_ONION-00B/recount.py). Ничего из хранилищ не исполняется.
set -euo pipefail
unset ANTHROPIC_API_KEY
D=experiments/2026-12-25_ONION-00B; date -u +"начало: %FT%TZ"; git --version; sha256sum "$D"/recount.py "$D"/hist.py
python3 "$D/test_recount.py"
python3 -u "$D/recount.py" "$1" gha_out/onion00b_run_*/programs_*.json.xz
date -u +"конец: %FT%TZ"
