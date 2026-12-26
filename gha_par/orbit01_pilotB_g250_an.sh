#!/bin/bash
# ORBIT-01 (КВ-2, слово автора 07.12.2026: «Да, делай КВ-1 и КВ-2»): разбор пилота Б на 250 поколений (сиды 9500–9539)
# на раннере: порог «решено» по правилу наибольшего разрыва, сводка по условиям (уровень пилота), мощность той же
# функцией, что выносит вердикт, и параметры теста (порог, число сидов, какие проверки с вердиктом).
# Правила — RULES_BEFORE_DATA.md §5 и поправки 1–5; правило «пол и потолок» применяется в последний раз (поправка 5).
# Ожидания до данных — journal/DECISIONS.md, 07.12.2026, 17:02 и 18:33 UTC.
# Вход: gha_out/orbit01_pilotB_g250_p*/ (20 частей, 920 прогонов; поля error пусты — tools/raw_status.py),
#       experiments/2026-12-07_ORBIT-01/config_pilotB_g250.json, params_base.json.
# Выход: threshold.json, params_pilotB.json, pilotB.json и pilotB.md (со списком условий-близнецов), power.json и
#        power.md, params_test.json.
# Тело задания — experiments/2026-12-07_ORBIT-01/jobs/pilotB_an.sh. Отслеживаемых файлов задание не меняет.
set -euo pipefail
exec bash experiments/2026-12-07_ORBIT-01/jobs/pilotB_an.sh "$1" pilotB_g250
