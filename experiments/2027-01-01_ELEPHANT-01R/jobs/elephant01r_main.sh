#!/usr/bin/env bash
# СЛОН-01R, проверка: две ступени одним заданием. План — PREREG-ELEPHANT-01R.md, зафиксирован до запуска.
# Не хватило времени — следующее задание под новым именем и с RUNS=(gha_out/elephant01r_main), остальное то же.
set -euo pipefail
OUT="$(realpath "$1")"; source experiments/2027-01-01_ELEPHANT-01R/paid.sh
python3 -m pip install -q --disable-pip-version-check "numpy==2.5.3" "scipy==1.18.1"
RUNS=()
source "$E/main.sh"
