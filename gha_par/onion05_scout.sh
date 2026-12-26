#!/bin/bash
# ONION-05, разведка: размеры, даты и языки больших открытых программ одного издателя (клоны Adobe) и кандидатов в сравнение. Бесплатно.
# Чужой код только читается. Сходство программ здесь не считается. Попытка 1.
set -euo pipefail
OUT="$PWD/$1"; W="$RUNNER_TEMP/onion05"; mkdir -p "$W"
python3 -I experiments/2026-12-26_ONION-05/bench/scout.py "$OUT" "$W"
