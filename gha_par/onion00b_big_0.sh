#!/bin/bash
# ONION-00B, сверка после данных (DEVIATIONS.md, пункт 11): файлы длиннее 2 МБ и переезды из не-кода в код, часть 0 из 6
exec bash experiments/2026-12-25_ONION-00B/jobs/big.sh "$1" 0 6
