#!/bin/bash
# Проверка: токен GitHub не лежит в настройках git во время шага «Прогон» (слово автора 10.12.2026: «делай»; ERRORS № 379).
# Пометки ключа в скрипте нет. Печатает только «есть / нет» и «да / нет»; ничего не вызывает, трат нет. Пишет только в $OUT.
# Если результаты этого задания попали в ветку, значит, токен дошёл до шага коммита.
set -uo pipefail
OUT="$(realpath "$1")"
if [ -n "${ANTHROPIC_API_KEY+x}" ]; then v="есть"; else v="нет"; fi
if [ -n "${GITHUB_TOKEN+x}" ]; then g="есть"; else g="нет"; fi
if git config --get-regexp 'extraheader' >/dev/null 2>&1; then t="есть"; else t="нет"; fi
if sudo -n true >/dev/null 2>&1; then s="да"; else s="нет"; fi
echo "переменная ANTHROPIC_API_KEY в окружении: $v; переменная GITHUB_TOKEN в окружении: $g; заголовок авторизации GitHub в настройках git: $t; sudo без пароля: $s" | tee "$OUT/gate.txt"
