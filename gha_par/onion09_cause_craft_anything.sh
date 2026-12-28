#!/bin/bash
# ONION-09: какие из сломавшихся проверок craft-anything снова проходят, если вернуть в библиотеке одну перемену (experiments/2026-12-28_ONION-09/DEVIATIONS.md, п. 3). Бесплатно. Попытка 2 (первая остановилась до сборки: сценарий искал исходники библиотеки раньше, чем их скачал cargo).
MODE=cause bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" craft-anything
