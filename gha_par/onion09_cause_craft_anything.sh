#!/bin/bash
# ONION-09: какие из сломавшихся проверок craft-anything снова проходят, если вернуть в библиотеке одну перемену (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 3). Бесплатно. Попытка 1.
MODE=cause bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" craft-anything
