#!/bin/bash
# ONION-09: собственные проверки texturecraft после второго круга исправлений (DEVIATIONS.md, п. 11) — на своей ревизии и на общей. Бесплатно. Попытка 1.
JOBS=2 THREADS=2 MEMORY=13g MODE=tests ROUND=fixed bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
