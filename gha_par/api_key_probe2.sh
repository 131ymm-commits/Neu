#!/bin/bash
# Проба ключа Anthropic API без трат, повтор 09.12 перед пилотом CVO-01 (первая проба — gha_out/api_key_probe: секрет был пуст): GET /v1/models.
# Печатается только код HTTP, тип ошибки и список id моделей; ключ не печатается нигде. Пишет только в $OUT.
set -uo pipefail
OUT="$(realpath "$1")"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан" | tee "$OUT/probe.txt"; exit 0; fi
code=$(curl -s -o "$OUT/body.json" -w "%{http_code}" https://api.anthropic.com/v1/models -H "x-api-key: $ANTHROPIC_API_KEY" -H "anthropic-version: 2026-10-21")
python3 - "$OUT/body.json" "$code" <<'PY' | tee "$OUT/probe.txt"
import json, sys
code = sys.argv[2]
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:                                           # noqa: BLE001
    d = {'parse_error': type(e).__name__}
print('HTTP', code)
if isinstance(d, dict) and d.get('type') == 'error':
    e = d.get('error') or {}
    print('ошибка:', e.get('type'), '|', str(e.get('message', ''))[:200])
elif isinstance(d, dict) and 'data' in d:
    print('моделей:', len(d['data']), '| id:', ', '.join(m.get('id', '?') for m in d['data']))
else:
    print('ответ без data:', str(d)[:200])
PY
rm -f "$OUT/body.json"
