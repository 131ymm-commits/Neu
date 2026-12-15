#!/bin/bash
# LADDER-01, сухой прогон (15.12.2026; слова автора: «две серии, запускай пилот»). План — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md.
# Сид 899 (вне пилота и теста), масштаб 1/10: детство и бюджет области ÷10. Каждая часть — дважды: ответы должны совпасть бит в бит
# (кроме полей времени). Время полного задания — экстраполяция ×10; допуск — 170 мин на задание (решение совета 94).
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy==2.5.5
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python3 kid/test_ladder.py | tee "$OUT/test_ladder.txt"
for part in life cause; do
  for rep in a b; do
    python3 kid/ladder.py $part 899 "$OUT/${part}_${rep}.json" 10 4 | tee -a "$OUT/runs.txt"
  done
done
python3 - "$OUT" <<'PY' | tee "$OUT/dry_check.txt"
import json, sys
o = sys.argv[1]
def strip(x):
    if isinstance(x, dict): return {k: strip(v) for k, v in x.items() if k != "sec"}
    if isinstance(x, list): return [strip(v) for v in x]
    return x
for part in ("life", "cause"):
    a, b = (json.load(open(f"{o}/{part}_{r}.json")) for r in "ab")
    print(f"{part}: повтор бит в бит — {'да' if strip(a) == strip(b) else 'НЕТ'}; время {a['sec']:.0f} и {b['sec']:.0f} с; "
          f"полное задание ≈ {10 * max(a['sec'], b['sec']) / 60:.0f} мин (допуск 170)")
    secs = []
    for key in ("refs", "chains", "noarea", "arms"):
        for r in a.get(key, []): secs.append((r["sec"], key, r["arm"], r.get("area", "")))
    secs.append((a["child"]["sec"], "child", "child", ""))
    if "child_nb" in a: secs.append((a["child_nb"]["sec"], "child", "child_nb", ""))
    print("  самые долгие задачи (с, масштаб 1/10):", sorted(secs, reverse=True)[:6])
    print("  сумма задач, ядро-ч полного задания ≈", round(10 * sum(s for s, *_ in secs) / 3600, 2))
    print("  отпечатки детства:", a["child"]["fp"])
    if part == "life":
        for c in a["chains"]: print("  ", c["arm"], [(x["event"].get("H"), round(x["event"]["maxdP"], 7), round(x["event"]["kl"], 4)) for x in c["areas"]])
    else:
        for r in a["arms"]: print("  ", r["arm"], {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r["event"].items() if k in ("kl", "target", "sigma")})
PY
