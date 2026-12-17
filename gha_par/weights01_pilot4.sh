#!/bin/bash
# WEIGHTS-01 (линия ВЕСА-1), четвёртый пилот — нули законов для PREREG (README, «Третий пилот: итоги», «Что меняется после пилота»):
# М5⊥ — ст. откл. нуля случайных знаков и z; М2 — 199 выборок случайных знаков; М6 — n и z перестановки. Сухой прогон сводки
# вердиктов (verdict.py --all) на настоящем json. Две цепочки:
#   (а) та же, что в третьем пилоте (до дня 7) — сверка прежних полей с json третьего пилота: правка кода их не трогает;
#   (б) она же и день 8 школы (рост H 240 → 270) — ещё одна пара для пилотных частот критериев.
# Все снимки видены: всё по ним — пост-хок и описательно. Пороги и мощность PREREG — из лога и json этого задания.
set -euo pipefail
OUT=gha_out/weights01_pilot4; mkdir -p "$OUT"
pip install -q numpy==2.5.5 scipy==1.18.1
{ echo "ревизия $(git rev-parse HEAD)"; lscpu | grep 'Model name'; nproc; python3 -c "import numpy, scipy; print('numpy', numpy.__version__, 'scipy', scipy.__version__)"; } | tee "$OUT/machine.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24
for t in test_wdiary test_wsym test_wdiary_r1 test_wdiary_r2 test_wdiary_r3 test_wdiary_r2_reviewer; do
  python3 kid/$t.py | tee "$OUT/selftest_$t.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest_$t.txt"
done
python3 experiments/2026-12-16_WEIGHTS-01/test_verdict.py | tee "$OUT/selftest_verdict.txt"; grep -q '^ИТОГ: всё прошло' "$OUT/selftest_verdict.txt"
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
C7="gha_out/kid5_msb_df_grow/state gha_out/kid6_grow/state gha_out/school_d01/state gha_out/school_d02/state gha_out/school_d03/state gha_out/school_d04/state gha_out/school_d05/state gha_out/school_d06/state gha_out/school_d07/state"
run_chain a $C7
python3 - "$OUT/wdiary_a.json" gha_out/weights01_pilot3/wdiary.json <<'PY' | tee "$OUT/compare_pilot3.txt"
import json, math, sys
NEW = {"mc_B", "mc_ge_S", "mc_ge_all", "mc_max_S", "mc_max_all", "mc_sd_S", "mc_sd_all", "sd_signs_all", "z_all", "n", "z_perm"}
a, b = (json.load(open(f)) for f in sys.argv[1:3]); diff, same, worst, extra = [], 0, 0., 0
def walk(x, y, path):
    global same, worst, extra
    if isinstance(x, dict):
        for k in x:
            if k in NEW and k not in (y or {}): extra += 1; continue
            if not isinstance(y, dict) or k not in y: diff.append(path + "/" + str(k) + " (нет в пилоте 3)"); continue
            walk(x[k], y[k], path + "/" + str(k))
        for k in (y or {}):
            if isinstance(y, dict) and k not in x: diff.append(path + "/" + str(k) + " (нет в пилоте 4)")
    elif isinstance(x, list):
        if not isinstance(y, list) or len(x) != len(y): diff.append(path + " (длина)"); return
        for i, (u, v) in enumerate(zip(x, y)): walk(u, v, path + f"[{i}]")
    elif isinstance(x, float) and isinstance(y, (int, float)) and not isinstance(y, bool):
        r = abs(x - y) / max(abs(x), abs(y), 1e-300) if x != y else 0.; worst = max(worst, r)
        if r > 1e-9: diff.append(f"{path}: {x} против {y}")
        else: same += 1
    elif x == y: same += 1
    else: diff.append(f"{path}: {x!r} против {y!r}")
walk(a, b, "")
print(f"сверка с третьим пилотом: совпало {same} листьев, новых полей {extra}, расхождений больше 1e-9 (отн.) — {len(diff)}, наибольшее отн. {worst:.3g}")
for d in diff[:40]: print("  ", d)
PY
run_chain b $C7 gha_out/school_d08/state
python3 experiments/2026-12-16_WEIGHTS-01/verdict.py "$OUT/wdiary_b.json" --all --out "$OUT/verdict_all.json" | tee "$OUT/verdict_all.txt"
# сухой прогон режима «тест и повтор»: пары, кончающиеся днями 7 и 8 (оба видены — это проверка цепочки, не тест)
python3 experiments/2026-12-16_WEIGHTS-01/verdict.py "$OUT/wdiary_b.json" gha_out/school_d07/state gha_out/school_d08/state --out "$OUT/verdict_dry_7_8.json" | tee "$OUT/verdict_dry_7_8.txt"
