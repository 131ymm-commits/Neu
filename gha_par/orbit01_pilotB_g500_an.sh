#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор повторного пилота Б (500 поколений,
# сиды 9300–9339) на раннере: порог «решено» по правилу наибольшего разрыва, сводка по условиям (уровень пилота),
# мощность той же функцией, что выносит вердикт, и параметры теста (порог, число сидов, какие проверки с вердиктом).
# Правила — RULES_BEFORE_DATA.md §5 и поправки 1–4; ожидания до данных — journal/DECISIONS.md, 07.12.2026, 16:13 и 16:47 UTC.
# Вход: gha_out/orbit01_pilotB_g500_p*/ (20 частей, 920 прогонов; поля error пусты — tools/raw_status.py),
#       experiments/2026-12-07_ORBIT-01/config_pilotB_g500.json, params_base.json.
# Выход: threshold.json, params_pilotB.json, pilotB.json и pilotB.md, power.json и power.md, params_test.json.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilotB_an.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilotB_an.sh "$1" pilotB_g500
