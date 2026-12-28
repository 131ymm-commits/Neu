#!/bin/bash
# ONION-09: какие из сломавшихся проверок texturecraft снова проходят, если вернуть в библиотеке ещё одну перемену (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 8). Бесплатно. Попытка 1.
MODE=cause JOBS=2 THREADS=2 MEMORY=13g bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
