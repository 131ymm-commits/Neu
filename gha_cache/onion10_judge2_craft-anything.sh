#!/bin/bash
# кеш: o10-chimera2-52386011879
# ещё кеш: o10-craft-anything
# вместе: 18
# начало: пусто
# ONION-10: судья для craft-anything — раздельная программа, химера из восемнадцати и та же программа из общей базы, каждая дважды (план — experiments/2026-12-28_ONION-10/PLAN.md, §5). Бесплатно. Круг 2, попытка 1.
KEEP=x bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py tree craft-anything" "judge.py craft-anything обычная О"
