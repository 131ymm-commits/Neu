#!/bin/bash
# кеш: o10-toy-c
# вместе: 20
# начало: пусто
# ONION-10: вся цепочка на трёх игрушечных программах, потом сторож памяти на поддельных компиляторах (план — experiments/2026-12-28_ONION-10/PLAN.md). Бесплатно. Попытка 1 (в onion10_toy_b, попытка 4, сценарии стоят не в том порядке: сеть есть только у первого).
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "test_chain.py /work/toy" "test_guard.py /work/guardtest"
