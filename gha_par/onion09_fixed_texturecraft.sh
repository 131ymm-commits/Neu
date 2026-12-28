#!/bin/bash
# ONION-09: texturecraft после замечаний независимого проверяющего (DEVIATIONS.md, п. 7): компилятор. Бесплатно. Попытка 2 (п. 11).
JOBS=2 MEMORY=13g MODE=move ROUND=fixed bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" texturecraft
