#!/bin/bash
# ORBIT-01: сухой прогон цепочки теста на раннере — до регистрации. Вызов: bash jobs/dry_test.sh <папка вывода>
# 1) checks_analysis.py — цепочка разбора на искусственном выводе с подложенными эффектами, включая чтение исходов
#    и ставок (outcome_orbit.py, проверки А20–А24), условия-близнецы (А25, А26) и пересчёт вторым способом (numpy, scipy);
# 2) checks_test_chain.py — задания jobs/test_part.sh и jobs/test_an.sh на заглушках во временной копии репозитория:
#    сверка замороженных файлов, порядок шагов, коды выхода, остановка после ошибки, повтор байт в байт.
# Проверяется код и обвязка, а не опыт: числа выдуманы или получены на счёте в шесть поколений.
# У каждой проверки в json записано, чем она может провалиться. Отслеживаемых файлов задание не меняет.
set -euo pipefail
OUT="$(realpath "$1")"
D=experiments/2026-12-07_ORBIT-01
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3 scipy==1.18.1
python3 -c "import numpy, scipy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__, 'scipy', scipy.__version__)" | tee "$OUT/versions.txt"
{
  echo "начало: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
  echo "GITHUB_SHA=${GITHUB_SHA:-нет} GITHUB_RUN_ID=${GITHUB_RUN_ID:-нет}"
  lscpu | grep 'Model name' || true
  sha256sum "$D"/*.py "$D"/jobs/*.sh "$D/params_base.json" "$D/bets.json" tools/raw_status.py
} | tee "$OUT/machine.txt"
TMP="$(mktemp -d)"
fail=0
T0=$(date +%s)
( cd "$D" && python3 checks_analysis.py "$TMP/an" ) > "$OUT/checks_analysis.log" 2>&1 && c=0 || c=$?
echo "checks_analysis.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
[ "$c" = 0 ] || fail=1
cat "$OUT/checks_analysis.log"
T0=$(date +%s)
python3 "$D/checks_test_chain.py" "$TMP/chain" > "$OUT/checks_test_chain.log" 2>&1 && c=0 || c=$?
echo "checks_test_chain.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
[ "$c" = 0 ] || fail=1
cat "$OUT/checks_test_chain.log"
# в вывод идут итоги проверок; искусственные части и разборы заглушек не сохраняются
cp "$TMP/an/checks_analysis.json" "$OUT/" 2>/dev/null || true
cp "$TMP/chain/checks_test_chain.json" "$OUT/" 2>/dev/null || true
rm -rf "$TMP"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$fail"
