#!/bin/bash
# CHILD-01R: единственный запуск зарегистрированной цепочки анализа теста (PREREG-CHILD-01R §2, регистрация 6b33319) на раннере GitHub Actions.
# Место счёта перенесено из сессии на стороннюю площадку по правилу автора 15.11.2026, повторённому 29.11.2026; команды и порядок — как в PREREG.
# До счёта: суммы sha256 одиннадцати файлов сверяются с PREREG §2 (расхождение — стоп); сырой вывод runs.tar.gz должен дать 1800 файлов.
set -euo pipefail
OUT="$(realpath "$1")"
E=experiments/2026-11-29_CHILD-01R
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 -m pip install -q numpy==2.5.3
python3 -c "import numpy, platform; print('версии: python', platform.python_version(), 'numpy', numpy.__version__)" | tee "$OUT/versions.txt"
{ echo "начало: $(date -u +%H:%M:%S)"; echo "процессоров: $(grep -c ^processor /proc/cpuinfo)"; free -m | sed -n '2p'; } | tee "$OUT/machine.txt"
python3 - "$E" <<'PY' | tee "$OUT/hashes.txt"
import hashlib, os, re, sys
e = sys.argv[1]; txt = open(os.path.join(e, 'PREREG-CHILD-01R.md'), encoding='utf-8').read()
sec = txt.split('**Суммы sha256**', 1)[1].split('- **Сиды:**', 1)[0]
pairs = re.findall(r'`([\w.]+)` ([0-9a-f]{12})', sec)
bad = [f for f, h in pairs if hashlib.sha256(open(os.path.join(e, f), 'rb').read()).hexdigest()[:12] != h]
print('файлов в списке PREREG:', len(pairs), '| расхождений:', bad)
sys.exit(0 if len(pairs) == 11 and not bad else 1)
PY
tar -xzf $E/runs.tar.gz -C $E
n=$(ls $E/runs/*.json | wc -l); echo "файлов прогона: $n" | tee -a "$OUT/machine.txt"; [ "$n" = 1800 ]
cd $E
for step in "child01_analyze.py test" "secondary.py test" "recheck.py test" "facts.py test" "report_tables.py test"; do
  set -- $step; T0=$(date +%s)
  python3 $step > "$OUT/${1%.py}.log" 2>&1 && c=0 || c=$?
  echo "$step: код $c, $(( $(date +%s) - T0 )) с" | tee -a "$OUT/steps.txt"
done
for f in child01_results.json secondary_results.json recheck.json facts.json report_tables.md; do
  if [ -f "$f" ]; then cp "$f" "$OUT/"; else echo "нет файла $f" | tee -a "$OUT/steps.txt"; fi
done
echo "конец: $(date -u +%H:%M:%S)" | tee -a "$OUT/machine.txt"
