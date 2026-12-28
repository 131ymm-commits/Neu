#!/bin/bash
# кеш: o10-cause-soundcraft-own
# ещё кеш: o10-soundcraft
# вместе: 18
# начало: пусто
# ONION-10, проверка причины второго расхождения soundcraft: её собственная проверка convert_input_and_output_errors в первом задании (onion10_cause_soundcraft_enc) не запускалась. Та же перемена, но теперь работает весь судья с собственными проверками, и слова сломавшейся сохраняются. Кеш не сохраняется. Бесплатно. Попытка 1.
bash experiments/2026-12-28_ONION-10/run/box.sh "$1" "build.py cause soundcraft craft-audio+aac-encode+mp3-encode+vorbis-encode" "judge.py soundcraft причина"
rm -f ~/neu-cache/.save          # готовый файл больше не нужен
