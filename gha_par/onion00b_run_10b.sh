#!/bin/bash
# ONION-00B, замер: часть 10 из 12, второй запуск. Первый (onion00b_run_10) завис на скачивании нашего же хранилища, до счёта не дошёл. План и код те же.
exec bash experiments/2026-12-25_ONION-00B/jobs/run.sh "$1" sample.json 10 12
