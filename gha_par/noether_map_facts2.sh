#!/bin/bash
# Факты для раздела 52 карты проекта — повтор на слитом репозитории (после вливания веток «Дота» и Factorio 01.12.2026). Слова автора: «да пересобери. Но опять же работа только
# на внешних ресурсах. Гитхаб, Колаб, Кагл. Ты управляеш и контролируеш». Здесь: полная проверка ledger.py check на полной истории и сбор
# фактов tools/map_facts.py (журнал ошибок, активы, реестр и калибровка, слабости, «вдвое»). Отслеживаемые файлы не меняются: проверка идёт в копии.
set -euo pipefail
OUT="$(realpath "$1")"; export OMP_NUM_THREADS=1
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  lscpu | grep 'Model name' || true; echo "ядер: $(grep -c ^processor /proc/cpuinfo)"
  echo "история обрезана: $(git rev-parse --is-shallow-repository); коммитов: $(git rev-list --count HEAD)"
  sha256sum tools/map_facts.py tools/ledger.py tools/support_bits.py tools/self_calibration.py claims.jsonl journal/ERRORS.md journal/support_bits.json docs/PROJECT_MAP.md; } | tee "$OUT/machine.txt"
W=$(mktemp -d); git clone -q . "$W/repo"                       # копия: ledger.py check пересобирает CLAIMS.md, checkout не трогаем
( cd "$W/repo" && python3 tools/ledger.py check > "$OUT/check.log" 2>&1 ) && c1=0 || c1=$?
echo "ledger.py check: код $c1 (ненулевой — есть нарушения, это ожидаемо); строк ✗: $(grep -c '✗' "$OUT/check.log" || true)" | tee -a "$OUT/steps.txt"
python3 tools/map_facts.py "$OUT" --check-log "$OUT/check.log" > "$OUT/map_facts.log" 2>&1 && c2=0 || c2=$?
echo "map_facts.py: код $c2" | tee -a "$OUT/steps.txt"; tail -3 "$OUT/map_facts.log" | cut -c1-400 | tee -a "$OUT/steps.txt"
if [ "$c2" = 0 ]; then sha256sum "$OUT/facts.json" "$OUT/digest.md" | sed 's/^/sha256 вывода: /' | tee -a "$OUT/steps.txt"; fi
{ git status --porcelain --untracked-files=no | sed "s|^|изменён отслеживаемый файл: |" | head -5 || true; } | tee -a "$OUT/steps.txt"   # исправлено: прежний конвейер с grep обрывал задание (ERRORS № 289)
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c2
