#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор повторного пилота А (500 поколений,
# сиды 9200–9211) и выбор настроек по правилу, записанному до пилота (RULES_BEFORE_DATA.md, §5; поправки 3 и 4).
# Вход: gha_out/orbit01_pilotA_g500_p*/ (12 частей; поля error пусты — tools/raw_status.py).
# Выход: сводка, chosen.json (выбор по правилу), config_pilotA_g500_r2.json — только если лучший набор на краю сетки.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh "$1" 1 pilotA_g500
