#!/bin/bash
# ONION-09: после какой перемены библиотеки проверки texturecraft перестали проходить, деление пополам, часть 1 из 2 (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 6). Бесплатно. Попытка 1.
JOBS=2 THREADS=2 MEMORY=13g PART=1/2 MODE=when bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
