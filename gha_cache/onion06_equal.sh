#!/bin/bash
# кеш: antt
# Попытка 1. ONION-06: собрать проверщик AnTT и проверить, какие настоящие функции клонов сворачиваются в один эталон для всех входов.
set -euo pipefail
OUT=$(realpath "$1"); source experiments/2026-12-26_ONION-06/run/machine.sh
inside /proba/run/antt.sh
# мерка: семь настоящих функций клонов на Rust
inside -c 'rustc --edition 2021 -O -o /tmp/originals /proba/originals/originals.rs && /tmp/originals' | tee "$OUT/originals.txt"
inside /proba/run/equal.sh
inside /proba/run/recheck.sh
