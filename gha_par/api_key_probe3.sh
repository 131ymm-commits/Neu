#!/bin/bash
# Проба ключа Anthropic API без трат, третья — после слов автора 09.12 «имя ключа 0912. добавил в гитхабе. пробуй»; повтор — после «готово, 10 € на CVO-01».
# GET /v1/models двумя способами: curl с заголовком x-api-key и SDK anthropic 2.18.0 (как в CVO-01; шлёт Authorization: Bearer).
# Печатаются только: передан ли секрет, его длина, да/нет по формату и пробелам, код HTTP, тип ошибки и id моделей.
# Ни одного знака секрета (ERRORS № 372). Пишет только в $OUT.
set -uo pipefail
OUT="$(realpath "$1")"
if [ -z "${ANTHROPIC_API_KEY:-}" ]; then echo "секрет ANTHROPIC_API_KEY пуст или не передан" | tee "$OUT/probe.txt"; exit 0; fi
# Ни одного знака секрета в вывод: только длина и да/нет (ERRORS № 372; прежняя строка печатала первые 10 знаков).
K="$ANTHROPIC_API_KEY"
case "$K" in sk-ant-api*) pfx="да";; *) pfx="нет";; esac
if [ "$K" != "$(printf '%s' "$K" | tr -d '[:space:]')" ]; then ws="есть"; else ws="нет"; fi
echo "секрет передан; длина ${#K}; начинается с общего префикса ключей API (sk-ant-api): $pfx; пробелы или перевод строки внутри или по краям: $ws" | tee "$OUT/probe.txt"
unset K
code=$(curl -s -o "$OUT/body.json" -w "%{http_code}" https://api.anthropic.com/v1/models -H "x-api-key: $ANTHROPIC_API_KEY" -H "anthropic-version: 2026-10-21")
python3 - "$OUT/body.json" "$code" <<'PY' | tee -a "$OUT/probe.txt"
import json, sys
code = sys.argv[2]
try:
    d = json.load(open(sys.argv[1]))
except Exception as e:                                           # noqa: BLE001
    d = {'parse_error': type(e).__name__}
print('curl (x-api-key): HTTP', code)
if isinstance(d, dict) and d.get('type') == 'error':
    e = d.get('error') or {}
    print('  ошибка:', e.get('type'), '|', str(e.get('message', ''))[:200])
elif isinstance(d, dict) and 'data' in d:
    print('  моделей:', len(d['data']), '| id:', ', '.join(m.get('id', '?') for m in d['data']))
else:
    print('  ответ без data:', str(d)[:200])
PY
rm -f "$OUT/body.json"
python3 -m pip install -q anthropic==2.18.0
python3 - <<'PY' | tee -a "$OUT/probe.txt"
import anthropic
try:
    c = anthropic.Anthropic(max_retries=1, timeout=60.0)
    ids = [m.id for m in c.models.list(limit=100).data]
    print(f'SDK {anthropic.__version__} (Authorization: Bearer): моделей {len(ids)}; claude-haiku-5-5 в списке: {"claude-haiku-5-5" in ids}')
except anthropic.APIStatusError as e:
    print(f'SDK {anthropic.__version__}: ошибка {type(e).__name__} {e.status_code} | {str(getattr(e, "message", ""))[:200]}')
except Exception as e:                                           # noqa: BLE001
    print(f'SDK: ошибка {type(e).__name__}')
PY
