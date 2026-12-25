#!/usr/bin/env bash
# ONION-01, пилот: Sonnet строит одно тело набора; Haiku решает в нём шесть заданий по три раза; затем Sonnet решает те же задания в двух ветвях. Пределы ставятся перед запуском по остатку до 12 долларов.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2026-12-25_ONION-01/jobs/head.sh; source experiments/2026-12-25_ONION-01/jobs/paid.sh
G=__НАБОР__; T=__ЗАДАНИЯ__
pilot build "$OUT/build" --model sonnet --limit __A__ --groups "$G" --repeats 1
pilot join "$OUT/haiku" --model haiku --limit __B__ --bodies "$OUT/build" --body 1 --branches "чужое тело" --tasks "$T" --repeats 3 --threads 6
pilot join "$OUT/sonnet" --model sonnet --limit __C__ --bodies "$OUT/build" --body 1 --tasks "$T" --repeats 1 --threads 4
