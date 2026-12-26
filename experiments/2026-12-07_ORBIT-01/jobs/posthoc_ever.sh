#!/bin/bash
# ORBIT-01, ПОСТ-ХОК (после данных теста; вердиктов не меняет): те же проверки по мере «хоть раз был не ниже T»
# рядом с мерой регистрации «итог не ниже T». Вызов: bash jobs/posthoc_ever.sh <папка вывода>
# Шаги: сверка замороженных файлов -> пост-хок (posthoc_ever.py; функции вердикта — из замороженного analyze_orbit.py).
# Самопроверка внутри шага: по мере «итог» все ключи обязаны совпасть с test.json разбора регистрации, иначе код 1.
# Вход: вывод частей gha_out/orbit01_test_p*/, gha_out/orbit01_test_an/test.json, config_test.json, params_test.json.
# После первой ошибки остальные шаги не идут; код выхода 1. Отслеживаемых файлов задание не меняет.
set -euo pipefail
OUT="$(realpath "$1")"
ROOT="$(pwd)"
D=experiments/2026-12-07_ORBIT-01
AN="$ROOT/gha_out/orbit01_test_an"
python3 -c "import platform; print('версии: python', platform.python_version(), '(numpy и scipy шагам не нужны)')" | tee "$OUT/versions.txt"
DIRS=( "$ROOT"/gha_out/orbit01_test_p*/ )
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  lscpu | grep 'Model name' || true
  sha256sum "$D/frozen.json" "$D/posthoc_ever.py" "$AN/test.json"
  sha256sum "$ROOT"/gha_out/orbit01_test_p*/runs_part*.json || true
} | tee "$OUT/machine.txt"
fail=0
step() {  # step <имя> <команда...>: код выхода — в steps.txt; после первой ошибки остальные шаги не идут
  local name="$1"; shift
  if [ "$fail" != 0 ]; then echo "$name: пропущен после ошибки" | tee -a "$OUT/steps.txt"; return 0; fi
  local t0; t0=$(date +%s)
  "$@" && c=0 || c=$?
  echo "$name: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"
  [ "$c" = 0 ] || fail=1
}
in_d() { ( cd "$D" && "$@" ); }
to_file() { local f="$1"; shift; "$@" > "$f"; }
step "сверка замороженных файлов" to_file "$OUT/frozen_check.txt" python3 "$D/make_frozen.py" "$D/frozen.json" --check
step "пост-хок: мера «хоть раз»" in_d python3 posthoc_ever.py config_test.json params_test.json "$AN/test.json" "$OUT/posthoc_ever.json" "${DIRS[@]}"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
