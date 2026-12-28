#!/bin/bash
# кеш: o10-near
# вместе: 20
# начало: пусто
# ONION-10, попытка исправления: внутри stencilcraft лежит старая копия движка vectorcraft; пробую заменить её на нынешние куски vectorcraft одним списком подмен, без правки кода. Соберётся ли, говорит проверка компилятором (run/near.py). Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "near.py vectorcraft stencilcraft"
rm -f ~/neu-cache/.save
