#!/bin/bash
# WEIGHTS-01 (линия ВЕСА-1), третий пилот — после правок по р2 проверяющего (этап «пилот»): М5 с радиальной своего дня, база sign(p)
# без радиальной, γ⊥, прирост доли начала сверх радиального шага, нуль остатка М3ф и узлы 160–224, сила сопоставления на лестнице,
# бутстреп CKA М8 по пачкам проб (парная разность малыш − близнец), среднеквадратичный lr. Цепочка — та же и день 7 школы.
# Все снимки видены: всё по ним — пост-хок и описательно (README §6). Числа PREREG — только из лога и json этого задания.
# Зерно — то же, что у первого и второго пилотов; пуш gha_par/weights01_pilot3.sh запускает задание.
set -euo pipefail
OUT=gha_out/weights01_pilot3; mkdir -p "$OUT"
pip install -q numpy==2.5.5 scipy==1.18.1
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; nproc; python3 -c "import numpy, scipy; print('numpy', numpy.__version__, 'scipy', scipy.__version__)"; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
python3 kid/test_wdiary.py | tee "$OUT/selftest.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest.txt"
# Раунд проверяющего WEIGHTS-01 р1 «замысел», № 5: мутанты wsym.py, которые ловит только kid/test_wsym.py (S14 меняет дневник),
# и дополнение самопроверки (P1–P19: 45 живых мутантов проверяющего, меняющих поведение).
python3 kid/test_wsym.py | tee "$OUT/selftest_wsym.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest_wsym.txt"
python3 kid/test_wdiary_r1.py | tee "$OUT/selftest_r1.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest_r1.txt"
# Моя самопроверка правок после пилота (R1–R14) с положительными контролями.
python3 kid/test_wdiary_r2.py | tee "$OUT/selftest_r2.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest_r2.txt"
# Правки по р2 проверяющего (Т0–Т8) и копия его самопроверки р2 (четыре помеченные правки автора).
python3 kid/test_wdiary_r3.py | tee "$OUT/selftest_r3.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest_r3.txt"
python3 kid/test_wdiary_r2_reviewer.py | tee "$OUT/selftest_r2_reviewer.txt"
grep -q '^ИТОГ: всё прошло' "$OUT/selftest_r2_reviewer.txt"
CHAIN="gha_out/kid5_msb_df_grow/state gha_out/kid6_grow/state gha_out/school_d01/state gha_out/school_d02/state gha_out/school_d03/state gha_out/school_d04/state gha_out/school_d05/state gha_out/school_d06/state gha_out/school_d07/state"
for p in $CHAIN; do [ -f "$p/meta.json" ] || { echo "нет $p/meta.json — цепочка неполна"; exit 1; }; done
NOAH_SUBJ=$(python3 -c "import json, sys; print(max(int(json.load(open(p + '/meta.json')).get('subj', 0) or 0) for p in sys.argv[1:]))" $CHAIN)
export NOAH_SUBJ
echo "цепочка: $CHAIN; NOAH_SUBJ=$NOAH_SUBJ" | tee "$OUT/chain.txt"
s=$(date +%s)
python3 kid/wdiary.py --json "$OUT/wdiary.json" --probes 2000 --seed 16122028 $CHAIN | tee "$OUT/run.txt"
echo "время $(( $(date +%s) - s )) с" | tee -a "$OUT/run.txt"
