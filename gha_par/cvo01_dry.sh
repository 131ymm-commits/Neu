#!/bin/bash
# CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ», ред. 2: сухой прогон всей цепочки на раннере — без ключа API и без трат (заглушка), до пилота
# (CLAUDE.md, «Постановки с головами Claude»: «Сухой прогон всей цепочки на заглушках — до регистрации»). Шаги: проверки кода
# с настоящим SDK anthropic на подставном сетевом слое (CVO_REQUIRE_SDK=1); замок raw_status; генерация 50 задач (5 шаблонов ×
# зёрна 800000–800009; время и отбросы); прогон на заглушке с остановкой на пределе трат и продолжением с места; счёт.
# Задачи с правдой и ответы заглушки — во временной папке, не в репозитории. Пишет только в $OUT.
# Повтор 09.12 (после коммита результатов первого прогона, fa5ac7ef): код с правилом сбоев API — задача со сбоем не пишется
# и делается заново (DESIGN.md §8), проверка t_api_fail_redo.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-12-09_CVO-01
export OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 CVO_REQUIRE_SDK=1
python3 -m pip install -q numpy==2.5.3 anthropic==2.18.0
TMP=$(mktemp -d)
{ echo "начало: $(date -u +%H:%M:%S)"; echo "GITHUB_SHA: ${GITHUB_SHA:-—}"; echo "GITHUB_RUN_ID: ${GITHUB_RUN_ID:-—}"
  echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; lscpu | grep 'Model name' || true
  python3 -c "import numpy, anthropic, platform; print('python', platform.python_version(), 'numpy', numpy.__version__, 'anthropic', anthropic.__version__)"
  for f in cvo.py test_cvo.py dry_cvo.py; do echo "sha256 $f: $(sha256sum $E/$f | cut -c1-16)"; done; } | tee "$OUT/machine.txt"
step() { local name="$1"; shift; local T0=$(date +%s); local c=0; "$@" || c=$?; echo "$name: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"; return 0; }
step "проверки кода на заглушках (SDK на подставном сетевом слое)" bash -c "python3 $E/test_cvo.py > '$OUT/tests.log' 2>&1; grep -q '^провалов: 0 ' '$OUT/tests.log'"
step "замок raw_status" bash -c "python3 tools/test_raw_status.py > '$OUT/test_raw_status.log' 2>&1"
step "сухой прогон цепочки" bash -c "python3 $E/dry_cvo.py '$OUT' '$TMP' > '$OUT/dry.log' 2>&1"
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
rm -rf "$TMP"
