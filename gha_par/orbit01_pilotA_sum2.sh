#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор пилота А вместе с продлением сетки А2.
# По первой сводке (gha_out/orbit01_pilotA_sum/chosen.json) лучший набор условия mult_l1 стоял на нижнем краю сетки σ;
# по правилу RULES_BEFORE_DATA.md §5 сетка продлена на один шаг (config_pilotA2.json, 60 прогонов, те же сиды 9000–9011).
# Вход: gha_out/orbit01_pilotA_v2_p*/ (12 частей) и gha_out/orbit01_pilotA2_p*/ (3 части; поля error пусты).
# Выход: сводки обоих кругов, chosen.json (выбор по правилу), config_pilotA3.json — только если набор снова на краю.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh "$1" 2
