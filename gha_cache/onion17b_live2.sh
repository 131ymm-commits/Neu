#!/bin/bash
# начало: пусто
# частей: 7
# вместе: 7
# ONION-17B: положительный контроль коробки судьи (ворота 5), второй раз: в ней снова есть пустые папки заголовков и sh. Живые программы, собранные по рецептам авторов MirrorCode, проходят те же случаи в той же коробке, что и судимые. Бесплатно, моделей нет.
set -eo pipefail
OUT=$PWD/$1
E=$PWD/experiments/2026-12-31_ONION-17B
export PYTHONDONTWRITEBYTECODE=1
K=$(mktemp -d)
PARTS=("choose hexyl gron jq_simple" "cal uuidparse bitwise sed" "bib2json wren_cli gotree numfmt brotlid cprepro" "nonogrid mailauth tssql" texmacros giac_subset qsv_select)
date -u +%T
bash "$E/stand/image.sh" "$K/kit"
date -u +%T
# shellcheck disable=SC2086
python3 "$E/stand/refs.py" truth "$K/kit" ${PARTS[$2 - 1]} "$OUT/truth_$2.json"
date -u +%T
