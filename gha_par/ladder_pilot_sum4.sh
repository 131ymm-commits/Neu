#!/bin/bash
# LADDER-01, сводка 4 пилота (16.12.2026; слова автора: «да, 60 сидов и крыша 200 ч, В3 в log κ»). Сводка 3 и мощность В3 (план §6 п. 9):
# мощность правила В3 (К7) в симметричном log κ — мир «чистой причины» (закрытие 1, контроль 0) и средние пилота; правила решения В2 и В3
# (decision_b2, decision_b3 — на пилоте описательно, проверка цепочки); все прежние ключи — бит в бит как в сводке 3.
# Вход — те же json 30 заданий пилота (gha_out/ladder_p9{00..09}_{lifeA,lifeB,cause}/, run 49640103302), сиды 900–909: в тест не входят.
# Сводка считается дважды: с исключениями, посчитанными по пилоту, и со списками exclusions_pilot.json (путь теста) — числа обязаны совпасть.
set -euo pipefail
OUT="$(realpath "$1")"; CODE=4c3386ce8e97f19ceb9283defed3da463f719012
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
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --job-times experiments/2026-12-15_LADDER-01/pilot_job_times.json --json "$OUT/pilot_sum4.json" > /dev/null
python3 kid/ladder_read.py --life "${L[@]}" --cause "${C[@]}" --fixed-exclusions experiments/2026-12-15_LADDER-01/exclusions_pilot.json --job-times experiments/2026-12-15_LADDER-01/pilot_job_times.json --json "$OUT/pilot_sum4_fx.json" > /dev/null
python3 - "$OUT" <<'PY' | tee "$OUT/fx_check.txt"
import json, sys
o = sys.argv[1]; a, b = (json.load(open(f"{o}/{n}.json")) for n in ("pilot_sum4", "pilot_sum4_fx"))
same = json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
print("сводка со списками exclusions_pilot.json = сводка с исключениями по пилоту:", "да" if same else "НЕТ")
sys.exit(0 if same else 1)
PY
python3 - "$OUT" <<'PY' | tee "$OUT/sum3_check.txt"
import json, sys
o = sys.argv[1]; a = json.load(open(f"{o}/pilot_sum4.json")); b = json.load(open("gha_out/ladder_pilot_sum3/pilot_sum3.json"))
NEW = ("power_b3", "decision_b2", "decision_b3")
diff = sorted(k for k in set(a) | set(b) if k not in NEW and json.dumps(a.get(k), sort_keys=True) != json.dumps(b.get(k), sort_keys=True))
print("ключи сводки 4 без новых = сводка 3 (код cd353daf):", "да" if not diff else f"НЕТ {diff}"); print("новые ключи есть:", {k: k in a for k in NEW})
sys.exit(0 if not diff and all(k in a for k in NEW) else 1)
PY
echo "сводка: $OUT/pilot_sum4.json"
