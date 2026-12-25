#!/bin/bash
# ONION-00: основной замер — 400 случайных приложений каталога F-Droid, seed 20261225 (experiments/2026-12-25_ONION-00/PLAN.md). Вердикта нет.
set -euo pipefail
exec bash experiments/2026-12-25_ONION-00/jobs/onion00.sh "$1" 400 20261225
