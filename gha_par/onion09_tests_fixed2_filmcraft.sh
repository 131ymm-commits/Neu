#!/bin/bash
# ONION-09: собственные проверки filmcraft после замечаний независимого проверяющего (DEVIATIONS.md, п. 7) — на своей ревизии и на общей. Бесплатно. Попытка 2, после п. 11; первая снята.
MODE=tests ROUND=fixed bash experiments/2026-12-28_ONION-09/run/clone.sh "$1" filmcraft
