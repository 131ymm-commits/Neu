#!/bin/bash
# ONION-00B, проба: проверки, порчи, накрытие интервала и 36 посторонних программ (experiments/2026-12-25_ONION-00B). В замер не входит.
# Пятый запуск 25.12.2026: код исправлен по проверке кода (REVIEW.md), программы те же.
exec bash experiments/2026-12-25_ONION-00B/jobs/run.sh "$1" sample_pilot.json 0 1 проба
