#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор пилота А на 250 поколений (Поправка 5) вместе
# с продлением сетки. По первой сводке (gha_out/orbit01_pilotA_g250_sum/chosen.json) лучший набор у diag_l1 и tanh_l1
# стоял на верхнем краю сетки alpha, у smg_l1 — на нижнем; по правилу RULES_BEFORE_DATA.md §5 сетка продлена на один шаг
# (config_pilotA_g250_r2.json, 168 прогонов, те же сиды 9400–9411).
# Вход: gha_out/orbit01_pilotA_g250_p*/ (12 частей) и gha_out/orbit01_pilotA_g250_r2_p*/ (3 части; поля error пусты).
# Выход: сводки обоих кругов, chosen.json (выбор по правилу), config_pilotA_g250_r3.json — только если набор снова на краю.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilot_sum.sh "$1" 2 pilotA_g250
