#!/bin/bash
# ONION-09: какие из сломавшихся проверок texturecraft снова проходят, если вернуть в библиотеке одну перемену (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 3). Бесплатно. Попытка 1.
JOBS=2 THREADS=2 MEMORY=13g MODE=cause bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
