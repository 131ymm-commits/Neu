#!/bin/bash
# LADDER-01, сводка 3 пилота (16.12.2026; слова автора: «две серии, запускай пилот»). Причина — раунд 3 проверяющего (ERRORS № 438):
# сводка 2 и ещё: мощность ворот TOST по допускам, накладные расходы заданий в модели времени (pilot_job_times.json — время заданий пилота по GitHub API), мощность (а) с потолком по своей ссылке.
# Вход — те же json 30 заданий пилота (gha_out/ladder_p9{00..09}_{lifeA,lifeB,cause}/, run 49640103302), сиды 900–909: в тест не входят.
# Сводка считается дважды: с исключениями, посчитанными по пилоту, и со списками exclusions_pilot.json (путь теста) — числа обязаны совпасть.
set -euo pipefail
OUT="$(realpath "$1")"; CODE=cd353daf1f8b3ab337731f408f847eeb2113bbb0
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
git cat-file -e "$CODE^{commit}" || { echo "нет коммита кода $CODE — задание остановлено" | tee "$OUT/lock.txt"; exit 1; }
for f in kid/ladder_read.py kid/tstat.py kid/test_ladder_read.py tools/raw_status.py tools/test_raw_status.py experiments/2026-12-15_LADDER-01/exclusions_pilot.json experiments/2026-12-15_LADDER-01/pilot_job_times.json; do
  if git diff --quiet "$CODE" -- "$f"; then echo "$f — как в $CODE" | tee -a "$OUT/lock.txt"; else echo "$f ИЗМЕНЁН после $CODE — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; fi
done
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 tools/test_raw_status.py > "$OUT/test_raw_status.txt" 2>&1
python3 kid/ladder_read.py --selftest > "$OUT/ladder_read_selftest.txt" 2>&1
python3 kid/test_ladder_read.py kid > "$OUT/test_ladder_read.txt" 2>&1
L=(); C=()
for s in $(seq 900 909); do
  for p in lifeA lifeB; do f="gha_out/ladder_p${s}_${p}/${p}.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; L+=("$f"); done
  f="gha_out/ladder_p${s}_cause/cause.json"; [ -f "$f" ] || { echo "нет $f — задание остановлено" | tee -a "$OUT/lock.txt"; exit 1; }; C+=("$f")
done
echo "файлов: life ${#L[@]}, cause ${#C[@]}" | tee -a "$OUT/lock.txt"
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --job-times experiments/2026-12-15_LADDER-01/pilot_job_times.json --json "$OUT/pilot_sum3.json" > /dev/null
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --fixed-exclusions experiments/2026-12-15_LADDER-01/exclusions_pilot.json --job-times experiments/2026-12-15_LADDER-01/pilot_job_times.json --json "$OUT/pilot_sum3_fx.json" > /dev/null
python3 - "$OUT" <<'PY' | tee "$OUT/fx_check.txt"
import json, sys
o = sys.argv[1]; a, b = (json.load(open(f"{o}/{n}.json")) for n in ("pilot_sum3", "pilot_sum3_fx"))
same = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
print("сводка со списками exclusions_pilot.json = сводка с исключениями по пилоту:", "да" if same else "НЕТ")
sys.exit(0 if same else 1)
PY
echo "сводка: $OUT/pilot_sum3.json"
