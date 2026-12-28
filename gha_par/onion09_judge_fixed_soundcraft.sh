#!/bin/bash
# ONION-09: краснеют ли исправленные проверки soundcraft, если сломать то, что они берегут (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 9). Бесплатно. Попытка 1.
MODE=judge ROUND=fixed bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" soundcraft
