#!/usr/bin/env bash
# ONION-01, пилот: Sonnet строит одно тело набора (yaml, назван до трат); Haiku решает в нём те же шесть заданий столько раз, сколько решал их переходник. Числа ставит bench/rules.py sonnet перед запуском; Sonnet на стыках - отдельным заданием, если останутся деньги.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=__СУММА__; source experiments/2026-12-25_ONION-01/jobs/paid.sh
G=__НАБОР__; T=__ЗАДАНИЯ__
pilot build "$OUT/build" --model sonnet --limit __A__ --groups "$G" --repeats 1 --step-cost __ШАГ__
[ -n "$(ls "$OUT"/build/bodies/*-4.json.xz 2> /dev/null)" ] || { echo "тело не достроено: решать не в чем"; exit 0; }
# предел стыков - что осталось от предела задания, но не больше 0,80: цепочка оставляет им не меньше __B__, а у самого предела резерв шести потоков оборвал бы последние прогоны
B="$(python3 -c "import json; print(min(0.80, int(100 * ($LIMIT - json.load(open('$OUT/build/purse.json'))['потрачено'])) / 100))")"; echo "предел стыков $B"
pilot join "$OUT/haiku" --model haiku --limit "$B" --bodies "$OUT/build" --body 1 --branches "чужое тело" --tasks "$T" --repeats __R__ --threads 6
