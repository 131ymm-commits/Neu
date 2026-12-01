#!/bin/bash
# Опись веток origin, не влитых в main (tools/branch_inventory.py). Слова автора 01.12.2026: «Ветки тоже закрой если нет ничего интересного…
# работа только на внешних ресурсах». Задание только читает git: по каждой ветке — коммиты сверх main, файлы и записи журналов, которых нет в main.
set -euo pipefail
OUT="$(realpath "$1")"
python3 -c "import platform; print('версии: python', platform.python_version())" | tee "$OUT/versions.txt"; git --version | tee -a "$OUT/versions.txt"
git fetch -q origin '+refs/heads/*:refs/remotes/origin/*' && f=0 || f=$?
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA=${GITHUB_SHA:-?} GITHUB_RUN_ID=${GITHUB_RUN_ID:-?}"
  lscpu | grep 'Model name' || true; echo "ядер: $(grep -c ^processor /proc/cpuinfo)"
  echo "git fetch всех веток: код $f; история обрезана: $(git rev-parse --is-shallow-repository)"
  sha256sum tools/branch_inventory.py; echo "ветки origin и их головы:"; git for-each-ref --format='%(refname:short) %(objectname)' refs/remotes/origin; } | tee "$OUT/machine.txt"
python3 tools/branch_inventory.py "$OUT" > "$OUT/inventory.log" 2>&1 && c=0 || c=$?
echo "branch_inventory.py: код $c" | tee -a "$OUT/steps.txt"; cut -c1-300 "$OUT/inventory.log" | tee -a "$OUT/steps.txt"
if [ "$c" = 0 ]; then sha256sum "$OUT/inventory.json" "$OUT/inventory.md" | sed 's/^/sha256 вывода: /' | tee -a "$OUT/steps.txt"; fi
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
exit $c
