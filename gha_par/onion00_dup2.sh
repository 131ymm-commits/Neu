#!/bin/bash
# ONION-00: второй прогон на тех же 400 файлах, что в gha_out/onion00_dup/apps.json: разрез по сборщику, ступени повтора, строка на приложение (PLAN.md).
set -euo pipefail
exec bash experiments/2026-12-25_ONION-00/jobs/onion00.sh "$1" 400 20261225 gha_out/onion00_dup/apps.json
