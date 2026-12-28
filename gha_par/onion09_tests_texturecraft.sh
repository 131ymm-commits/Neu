#!/bin/bash
# ONION-09: собственные проверки texturecraft — на своей ревизии и на общей с правкой (план — experiments/2026-12-28_ONION-09/PLAN.md). Бесплатно. Попытка 2: на первой машина перестала отвечать через 69 минут, поэтому меньше сборщиков и предел памяти.
JOBS=2 THREADS=2 MEMORY=13g MODE=tests bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
