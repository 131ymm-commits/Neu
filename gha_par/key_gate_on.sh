#!/bin/bash
# needs: anthropic
# Проверка ворот ключа в neu-par.yml (слово автора 10.12.2026: «да»; ERRORS № 378). У этого задания пометка есть — ключ должен прийти.
# Ключ не используется и не печатается: только «есть / нет». API не вызывается, трат нет. Пишет только в $OUT.
set -uo pipefail
OUT="$(realpath "$1")"
if grep -qxF '# needs: anthropic' "$0"; then m="есть"; else m="нет"; fi
if [ -n "${ANTHROPIC_API_KEY+x}" ]; then v="есть"; else v="нет"; fi
if [ -n "${ANTHROPIC_API_KEY:-}" ]; then k="да"; else k="нет"; fi
if git config --get-regexp 'extraheader' >/dev/null 2>&1; then t="есть"; else t="нет"; fi
echo "пометка в скрипте: $m; переменная ANTHROPIC_API_KEY в окружении: $v; ключ непустой: $k; заголовок авторизации GitHub в настройках git (actions/checkout): $t" | tee "$OUT/gate.txt"
