#!/bin/bash
# кеш: o13-toy
# вместе: 20
# начало: пусто
# ONION-13, проверка цепочки на игрушечных программах с заранее известным ответом (PLAN.md, §9). Бесплатно. Попытка 1.
R=experiments/2026-12-29_ONION-13/run; bash $R/start.sh toy "$1" 1 && python3 -B $R/toycheck.py "$1/toy.json"
