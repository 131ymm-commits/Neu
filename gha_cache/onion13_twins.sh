#!/bin/bash
# кеш: o13-twins
# вместе: 20
# начало: пусто
# собрать: o10-chimera-52354161989 o10-chimera-b-52359108535
# ONION-13, попутно †: чем отличаются две сборки одной и той же химеры на разных машинах (PLAN.md, §11). Бесплатно. Попытка 1.
sudo chown -R "$USER" "$HOME/neu-cache-all"; python3 -B experiments/2026-12-29_ONION-13/run/twins.py "$HOME/neu-cache-all" "$1"
