#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): пилот А, продление сетки у края по правилу,
# записанному до данных (experiments/2026-12-07_ORBIT-01/RULES_BEFORE_DATA.md, §5): у mult_l1 лучший набор лёг на нижний
# край по sigma (gha_out/orbit01_pilotA_sum/), добавляется строка sigma = 0,05 по всем alpha. Сиды те же, 9000–9011.
# Часть 0 из 3 — сиды с остатком 0 от деления на 3, 20 прогонов. Тело задания — experiments/2026-12-07_ORBIT-01/jobs/run_part.sh.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/run_part.sh pilotA2 0 3 "$1"
