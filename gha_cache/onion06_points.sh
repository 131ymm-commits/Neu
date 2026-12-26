#!/bin/bash
# кеш: antt
# Попытка 1. ONION-06, после отчёта: совпадают ли мои записи семи функций на AnTT с настоящими функциями клонов (DEVIATIONS.md, п. 3).
set -euo pipefail
OUT=$(realpath "$1"); source experiments/2026-12-26_ONION-06/run/machine.sh
inside /proba/run/antt.sh
inside /proba/run/points.sh
