#!/bin/bash
# ONION-00: третий прогон на тех же 400 файлах: семейства корня только по читаемому коду, чьё «не найдено по имени», кривая по видам сборок (PLAN.md).
set -euo pipefail
exec bash experiments/2026-12-25_ONION-00/jobs/onion00.sh "$1" 400 20261225 gha_out/onion00_dup/apps.json
