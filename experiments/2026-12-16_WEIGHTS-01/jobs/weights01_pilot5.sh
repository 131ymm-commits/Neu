#!/bin/bash
# WEIGHTS-01 (линия ВЕСА-1), пятый пилот — дни 1–10 школы для таблиц PREREG (README, «Четвёртый пилот: итоги»: «Пилот дополняется днями 9 и 10»).
# Слова автора: «у нас есть результат. Веса. Есть матиматика. Формула или что то еще. Как меняются веса и как они соответствуют друг другу.»
# (1) цепочка kid5, kid6, дни 1–10 → wdiary_c.json; verdict.py --all — проходы законов З1–З6 и прогнозов П1–П6 по парам;
# (2) null_z6.py — уровень З6: нуль перестановок на настоящих ΔU_n (B = 2000); правило — 1/B на день, если ни одной пары ≤ 0,8,
#     иначе у З6 уровня нет и он идёт прогнозом;
# (3) prereg_tables.py — проходы по типам дней (рост / без роста), запасы, мощность «тест и повтор», α², биты, уровень серии;
# (4) сухой прогон режима «тест и повтор» на днях 9 и 10; сверка пар дней 1–8 с четвёртым пилотом — описательно.
# Все снимки видены: всё здесь — пилот. Числа PREREG — из лога и json этого задания.
set -euo pipefail
OUT=gha_out/weights01_pilot5; mkdir -p "$OUT"
pip install -q numpy==2.5.5 scipy==1.18.1
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; nproc; python3 -c "import numpy, scipy; print('numpy', numpy.__version__, 'scipy', scipy.__version__)"; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
for t in test_wdiary test_wsym test_wdiary_r1 test_wdiary_r2 test_wdiary_r3 test_wdiary_r2_reviewer; do
  python3 kid/$t.py | tee "$OUT/selftest_$t.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest_$t.txt"
done
python3 experiments/2026-12-16_WEIGHTS-01/test_verdict.py | tee "$OUT/selftest_verdict.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest_verdict.txt"
python3 experiments/2026-12-16_WEIGHTS-01/prereg_tables.py --selftest | tee "$OUT/selftest_tables.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest_tables.txt"
run_chain () {  # $1 — имя, дальше снимки
  local name=$1; shift
  for p in "$@"; do [ -f "$p/meta.json" ] || { echo "нет $p/meta.json — цепочка неполна"; exit 1; }; done
  NOAH_SUBJ=$(python3 -c "import json, sys; print(max(int(json.load(open(p + '/meta.json')).get('subj', 0) or 0) for p in sys.argv[1:]))" "$@")
  export NOAH_SUBJ
  echo "$name: цепочка $*; NOAH_SUBJ=$NOAH_SUBJ" | tee -a "$OUT/chain.txt"
  local s=$(date +%s)
  python3 kid/wdiary.py --json "$OUT/wdiary_$name.json" --probes 2000 --seed 16122028 "$@" | tee "$OUT/run_$name.txt"
  echo "время $(( $(date +%s) - s )) с" | tee -a "$OUT/run_$name.txt"
}
C10="gha_out/kid5_msb_df_grow/state gha_out/kid6_grow/state gha_out/school_d01/state gha_out/school_d02/state gha_out/school_d03/state gha_out/school_d04/state gha_out/school_d05/state gha_out/school_d06/state gha_out/school_d07/state gha_out/school_d08/state gha_out/school_d09/state gha_out/school_d10/state"
run_chain c $C10
E=experiments/2026-12-16_WEIGHTS-01
python3 $E/verdict.py "$OUT/wdiary_c.json" --all --out "$OUT/verdict_all.json" | tee "$OUT/verdict_all.txt"
python3 $E/verdict.py "$OUT/wdiary_c.json" gha_out/school_d09/state gha_out/school_d10/state --out "$OUT/verdict_dry_9_10.json" | tee "$OUT/verdict_dry_9_10.txt"
s=$(date +%s); python3 $E/null_z6.py "$OUT/null_z6.json" 2000 $C10 | tee "$OUT/null_z6.txt"; echo "время $(( $(date +%s) - s )) с" | tee -a "$OUT/null_z6.txt"
python3 $E/prereg_tables.py "$OUT/verdict_all.json" "$OUT/null_z6.json" --out "$OUT/prereg_tables.json" | tee "$OUT/prereg_tables.txt"
python3 - "$OUT/verdict_all.json" gha_out/weights01_pilot4/verdict_all.json <<'PY' | tee "$OUT/compare_pilot4.txt"
import json, sys
a, b = (json.load(open(f, encoding="utf-8")) for f in sys.argv[1:3])
A = {p["k"]: p for p in a["pairs"]}; same = diff = 0; worst = 0.0; ex = []
for p in b["pairs"]:
    q = A.get(p["k"])
    if q is None: ex.append(f"пары {p['k']} нет в пилоте 5"); continue
    for n, it in p["items"].items():
        for key, v in it["values"].items():
            u = q["items"][n]["values"].get(key)
            if isinstance(v, (int, float)) and isinstance(u, (int, float)) and v is not None and u is not None:
                r = abs(u - v) / max(abs(u), abs(v), 1e-300) if u != v else 0.0; worst = max(worst, r)
                if r > 1e-9: diff += 1; ex.append(f"пара {p['k']} {n}.{key}: {u} против {v}")
                else: same += 1
            elif u != v: diff += 1; ex.append(f"пара {p['k']} {n}.{key}: {u} против {v}")
            else: same += 1
        if it["pass"] != q["items"][n]["pass"]: ex.append(f"пара {p['k']} {n}: проход {q['items'][n]['pass']} против {it['pass']}")
print(f"пары дней 1–8 против четвёртого пилота (описательно): совпало {same} чисел, расходится {diff}, наибольшее отн. {worst:.3g}")
for e in ex[:30]: print("  ", e)
PY
