#!/bin/bash
# REG32-01, сухой прогон 2 (замысел, 16.12.2026): ветви шагов на размышление (№ 49) — think, thinkpre — и base2 (= base) рядом с base на одной
# машине; сид 89 (вне пилота и теста), 3000 шагов, H 210. Цель — самопроверка на раннере, время шага ветвей с пустым шагом для запаса
# задания B (≤ 170 мин) и сверка base2 = base бит в бит на одной машине. Не опыт: числа точности здесь ничего не решают.
set -euo pipefail
OUT="$1"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32.py --selftest > "$OUT/selftest.txt" 2>&1 || { echo "самопроверка не прошла"; cat "$OUT/selftest.txt"; exit 1; }
tail -1 "$OUT/selftest.txt"
python3 kid/reg32_read.py --selftest > "$OUT/selftest_read.txt" 2>&1 || { echo "самопроверка сводки не прошла"; cat "$OUT/selftest_read.txt"; exit 1; }
tail -1 "$OUT/selftest_read.txt"
date -u +"жизни с %H:%M:%S UTC"
for arm in base base2 think thinkpre; do python3 kid/reg32.py "$OUT/runs" --arm $arm --seeds 89-89 --steps 3000 > "$OUT/$arm.txt" 2>&1 & done
wait
date -u +"конец %H:%M:%S UTC"
cat "$OUT"/base.txt "$OUT"/base2.txt "$OUT"/think.txt "$OUT"/thinkpre.txt
python3 - "$OUT" <<'PY'
import json, sys
R = {a: json.load(open(f"{sys.argv[1]}/runs/{a}_s89.json")) for a in ("base", "base2", "think", "thinkpre")}
for a, d in R.items():
    print(a, "шаг, мс:", round(1000 * d["seconds"] / d["steps"], 2), "пустые шаги первой пачки:", d["zero_rows"], "(T =", d["T_first"], ")",
          "длина 7:", round(d["final"]["acc7"], 4), "b mod 7 (пробник):", d["probe"]["bmod7"]["acc"])
same = all(json.dumps(R["base"][k], sort_keys=True) == json.dumps(R["base2"][k], sort_keys=True) for k in ("final", "curve", "probe", "data_hash", "init_hash"))
print("base2 = base бит в бит на одной машине:", same)
print("время think / base:", round(R["think"]["seconds"] / R["base"]["seconds"], 3), "thinkpre / base:", round(R["thinkpre"]["seconds"] / R["base"]["seconds"], 3))
PY
