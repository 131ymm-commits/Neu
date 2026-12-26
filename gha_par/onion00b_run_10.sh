#!/bin/bash
# ONION-00B, замер: часть 10 из 12 (experiments/2026-12-25_ONION-00B, план - PLAN.md). Истории правок программ списка читаются командами git; ничего из них не исполняется.
exec bash experiments/2026-12-25_ONION-00B/jobs/run.sh "$1" sample.json 10 12
