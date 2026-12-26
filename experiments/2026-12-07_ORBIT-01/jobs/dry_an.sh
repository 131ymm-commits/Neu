#!/bin/bash
# ORBIT-01: сухой прогон цепочки разбора на раннере — искусственный вывод этапа с подложенными эффектами.
# Вызов: bash jobs/dry_an.sh <папка вывода>
# Проверяется код разбора (порог, вердикты, контроли, пересчёт вторым способом, коды выхода), а не опыт: числа выдуманы.
# У каждой проверки в checks_analysis.json записано, чем она может провалиться.
# Отслеживаемых файлов задание не меняет: пишет только в папку вывода (и в свою временную папку).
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
  sha256sum "$D/analyze_orbit.py" "$D/recheck_orbit.py" "$D/checks_analysis.py" "$D/synth_stage.py" "$D/make_config.py" \
            "$D/make_params.py" "$D/make_plan.py" "$D/pilot_summary.py" "$D/params_base.json"
} | tee "$OUT/machine.txt"
TMP="$(mktemp -d)"
T0=$(date +%s)
( cd "$D" && python3 checks_analysis.py "$TMP/work" ) > "$OUT/checks_analysis.log" 2>&1 && c=0 || c=$?
echo "checks_analysis.py: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
cat "$OUT/checks_analysis.log"
# в вывод идут итог проверок и малые файлы; искусственные части (десятки МБ) не сохраняются
cp "$TMP/work/checks_analysis.json" "$OUT/" 2>/dev/null || true
cp "$TMP/work/threshold.json" "$TMP/work/base.md" "$TMP/work/params.json" "$OUT/" 2>/dev/null || true
rm -rf "$TMP"
echo "конец: $(date -u +%Y-%m-%dT%H:%M:%SZ)" | tee -a "$OUT/machine.txt"
exit "$c"
