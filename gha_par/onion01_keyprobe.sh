#!/bin/bash
# ONION-01, проба до трат (слово автора 25.12.2026: «Запустить пилот ONION-01»). Токены не расходуются: только список моделей.
# Смотрит: виден ли заданию секрет с ключом (сам ключ не печатается), какие модели доступны, есть ли docker и работает ли в нём запуск без сети.
set -euo pipefail
OUT="$(realpath "$1")"
echo "начало: $(date -u +%H:%M:%S) GITHUB_SHA=${GITHUB_SHA:-нет}" | tee "$OUT/probe.txt"
echo "процессор: $(lscpu | grep 'Model name' | sed 's/.*: *//'), ядер $(grep -c ^processor /proc/cpuinfo), память $(free -g | awk '/Mem:/{print $2}') ГБ" | tee -a "$OUT/probe.txt"
python3 -m pip install -q "anthropic"
OUT_DIR="$OUT" python3 - <<'PY' | tee -a "$OUT/probe.txt"
import json, os, sys
import anthropic
print('версия SDK:', anthropic.__version__)
if not os.environ.get('ANTHROPIC_API_KEY'):
    print('ключ в окружении: нет (секрет не задан)')
    sys.exit(0)
print('ключ в окружении: есть')
try:
    ms = list(anthropic.Anthropic().models.list())
    print('моделей видно:', len(ms))
    json.dump([{'id': m.id, 'вход': getattr(m, 'max_input_tokens', None), 'выход': getattr(m, 'max_tokens', None)} for m in ms], open(sys.argv[1] if len(sys.argv) > 1 else os.environ['OUT_DIR'] + '/models.json', 'w'), ensure_ascii=False, indent=1)
except anthropic.AuthenticationError:
    print('ключ не принят (ошибка входа)')
except anthropic.PermissionDeniedError:
    print('ключу запрещён список моделей')
except anthropic.APIStatusError as e:
    print('ошибка API:', e.status_code)
except anthropic.APIConnectionError:
    print('нет соединения с API')
PY
echo "docker: $(docker --version)" | tee -a "$OUT/probe.txt"
docker pull -q python:3.13-slim > /dev/null && docker image inspect python:3.13-slim --format '{{index .RepoDigests 0}}' | tee -a "$OUT/probe.txt"
docker run --rm --network none --memory 1g --pids-limit 128 --read-only --tmpfs /tmp python:3.13-slim python3 -c "
import socket, sys
print('python в песочнице', sys.version.split()[0])
try:
    socket.create_connection(('1.1.1.1', 443), 3); print('сеть в песочнице: ЕСТЬ')
except OSError as e:
    print('сеть в песочнице: нет')
" | tee -a "$OUT/probe.txt"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/probe.txt"
