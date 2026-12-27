#!/bin/bash
# ONION-07: собственные проверки designcraft на своей и на самой свежей ревизии; повтор после пропажи машины, две сборки сразу вместо четырёх (план — experiments/2026-12-26_ONION-07/PLAN.md, DEVIATIONS.md). Бесплатно. Попытка 2.
MODE=tests JOBS=2 bash experiments/2026-12-26_ONION-07/run/clone.sh "$1" designcraft
