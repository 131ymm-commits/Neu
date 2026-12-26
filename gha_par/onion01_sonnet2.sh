#!/usr/bin/env bash
# ONION-01, пилот: Sonnet на стыках - шесть заданий yaml, обе ветви, по разу; тело - её же (план, §8: «из остатка»). Предел - остаток общего счётчика с запасом; догадка - 1,5-3,5 доллара.
set -euo pipefail
OUT="$(realpath "$1")"; LIMIT=7.0; source experiments/2026-12-25_ONION-01/jobs/paid.sh
pilot join "$OUT/join" --model sonnet --limit 7.00 --bodies gha_out/onion01_sonnet/build --body 1 --branches "переходник,тело" --tasks Y1,Y2,Y3,Y4,Y5,Y6 --repeats 1 --threads 6
