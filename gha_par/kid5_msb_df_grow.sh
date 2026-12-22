#!/bin/bash
# Ной-малыш, мозг для телефона по правилу волн 11–12 (KIDLAB-01; держится и по парному t, docs/2026-12-14_recheck_t.md): GRU H 90, длины 1–7,
# чтение от старшей цифры (msb) и сон «та же задача, новые числа» (dreamfresh). Тень весов β = 0,999 — только для считывания: брать ли её телефону,
# решит волна 13; обучение с тенью бит в бит как без неё (проверено на заглушке). Рост с нуля: прежний мозг kid4 читал от младшей цифры.
# Разработка, не опыт с вердиктом. Продолжается с gha_out/kid5_msb_df_grow/state/. Бюджет 170 минут — запас вдвое до предела шага 340 минут.
# Запуск 2 (14.12.2026, 15:20 UTC): продолжение роста с состояния запуска 1 (run 49282036591); выгрузка состояния запуска 1 на телефон — gha_par/kid5_export.sh.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
cd kid && KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 python3 kid2.py 4000 "../$OUT" "../$OUT/state" $((170*60))
