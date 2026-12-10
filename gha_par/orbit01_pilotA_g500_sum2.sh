#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор повторного пилота А (500 поколений) вместе
# с продлением сетки. По первой сводке (gha_out/orbit01_pilotA_g500_sum/chosen.json) лучший набор у iso_l0.25 и tanh_l1
# стоял на верхнем краю сетки alpha; по правилу RULES_BEFORE_DATA.md §5 сетка продлена на один шаг
# (config_pilotA_g500_r2.json, 120 прогонов, те же сиды 9200–9211).
# Вход: gha_out/orbit01_pilotA_g500_p*/ (12 частей) и gha_out/orbit01_pilotA_g500_r2_p*/ (3 части; поля error пусты).
# Выход: сводки обоих кругов, chosen.json (выбор по правилу), config_pilotA_g500_r3.json — только если набор снова на краю.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh "$1" 2 pilotA_g500
