#!/usr/bin/env bash
# ONION-01, пилот, после данных: виноват ли общий читатель YAML в том, что программа в теле отвечает не как исходная. Просьбы - review/cause.json. Вызовов модели нет, ключ не нужен.
# Первое: те же программы, написанные моделью с нуля, без общей библиотеки, на файле со слиянием (<<). Второе: тело yaml-3, из которого убрана одна строка - yamale больше не берёт сборку словаря, написанную под cfn-flip.
# Жду до запуска: cfn-flip с нуля слияние прочтёт (исходная отказывается), остальные три на нём ответят как исходные (про случай dict у yamale с нуля не знаю); yamale в yaml-3 после правки ответит как исходная в обоих случаях, cfn-flip там же - без перемен.
set -euo pipefail
OUT="$(realpath "$1")"; unset ANTHROPIC_API_KEY
source experiments/2026-12-25_ONION-01/jobs/head.sh
bash "$E/bench/images.sh" libs orig > /dev/null
python3 -B "$E/bench/heir.py" "$E/review/cause.json" "$OUT/cause.json" gha_out/onion01_sets
