#!/bin/bash
# ONION-00: замер повторов кода в открытых приложениях Android. Описательный, вердикта нет (PLAN.md).
# Вызов: bash jobs/onion00.sh <папка вывода> <сколько приложений> <seed> [<готовый apps.json — взять те же файлы>]
# Шаги: сборка разборщика -> контроли на настоящем компиляторе -> выборка F-Droid -> проверка разборщика и его мутанты ->
# сверка с dexdump -> проверка разбора и её мутанты -> разбор. После первой ошибки остальные шаги не идут; код выхода 1.
# APK и DEX в репозиторий не попадают: только сводка, список приложений и журнал.
set -euo pipefail
OUT="$(realpath "$1")"; N="$2"; SEED="$3"; LIST=(); [ -n "${4:-}" ] && LIST=(--list "$(realpath "$4")")
D="$(cd "$(dirname "$0")/.." && pwd)"; W="$(mktemp -d)"
BT="$(ls -d "${ANDROID_HOME:-/usr/local/lib/android/sdk}"/build-tools/*/ | sort -V | tail -1)"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"; echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  lscpu | grep 'Model name' || true; nproc; df -h "$W" | tail -1; echo "build-tools: $BT"; gcc --version | head -1; javac -version 2>&1
  ( cd "$D" && sha256sum dexhash.c fetch_apps.py analyze.py organs.json test_dexhash.py test_analyze.py controls/make_controls.py )
} | tee "$OUT/machine.txt"
python3 -m pip install -q numpy 2>&1 | tail -1 || true
python3 -c "import numpy, platform; print('python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
fail=0
step() { local name="$1"; shift
  if [ "$fail" != 0 ]; then echo "$name: пропущен после ошибки" | tee -a "$OUT/steps.txt"; return 0; fi
  local t0; t0=$(date +%s); "$@" && c=0 || c=$?
  echo "$name: код $c, $(( $(date +%s) - t0 )) с" | tee -a "$OUT/steps.txt"; [ "$c" = 0 ] || fail=1; }
to_file() { local f="$1"; shift; "$@" > "$f" 2>&1; }
smallest() { find "$W/w/dex" -name '*.dex' -size +200k -printf '%s %p\n' | sort -n | head -1 | cut -d' ' -f2-; }
dexdump_check() { # число методов с кодом и единиц кода по dexdump против своего разборщика, первые шесть приложений
  local i m u r=0
  for i in 0 1 2 3 4 5; do [ -d "$W/w/dex/$i" ] || continue
    read -r m u < <(for f in "$W/w/dex/$i"/*.dex; do "$BT/dexdump" -d "$f"; done 2>/dev/null | awk '/^ *insns size *:/ {n++; s+=$4} END {print n+0, s+0}')
    python3 - "$W/w/apps.json" "$i" "$m" "$u" <<'P' || r=1
import json, sys
a = json.load(open(sys.argv[1]))[int(sys.argv[2])]
if not a['ok']: print(sys.argv[2], a['id'], 'не разобрано'); sys.exit(0)
m = sum(d['methods'] for d in a['dex_parsed']); u = sum(d['units'] for d in a['dex_parsed']); ok = (m, u) == (int(sys.argv[3]), int(sys.argv[4]))
print(a['id'], 'методов', m, 'единиц', u, '| dexdump', sys.argv[3], sys.argv[4], '|', 'сошлось' if ok else 'НЕ СОШЛОСЬ'); sys.exit(0 if ok else 1)
P
  done; return $r; }
step "сборка разборщика" gcc -O2 -Wall -Wextra -Werror -o "$W/dexhash" "$D/dexhash.c"
step "контроли на компиляторе" to_file "$OUT/controls.txt" python3 "$D/controls/make_controls.py" "$BT/d8" "$W/dexhash" "$W/ctl" "$OUT/controls.json"
step "выборка" python3 -u "$D/fetch_apps.py" "$W/w" "$W/dexhash" --n "$N" --seed "$SEED" "${LIST[@]}"
S=""; [ "$fail" = 0 ] && S="$(smallest)"
step "проверка разборщика" to_file "$OUT/test_dexhash.txt" python3 -I "$D/test_dexhash.py" "$W/dexhash" "$S" "$OUT/test_dexhash.json"
step "мутанты разборщика" bash "$D/mutants_dexhash.sh" "$S" "$OUT/mutants_dexhash.txt"
step "сверка с dexdump" to_file "$OUT/dexdump_check.txt" dexdump_check
step "проверка разбора" to_file "$OUT/test_analyze.txt" python3 "$D/test_analyze.py"
step "мутанты разбора" bash "$D/mutants_analyze.sh" "$OUT/mutants_analyze.txt"
step "разбор" python3 "$D/analyze.py" "$W/w" "$D/organs.json" "$OUT/result.json" --dexhash "$W/dexhash"
cp "$W/w/catalog.json" "$OUT/" 2>/dev/null || true
[ -f "$W/w/apps.json" ] && python3 - "$W/w/apps.json" "$OUT/apps.json" <<'P'
import json, sys
A = json.load(open(sys.argv[1])); open(sys.argv[2], 'w').write('[\n' + ',\n'.join(json.dumps(a, ensure_ascii=False) for a in A) + '\n]\n')
P
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
find "$D" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null || true
exit "$fail"
