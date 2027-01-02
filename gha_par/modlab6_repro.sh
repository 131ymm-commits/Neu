#!/bin/bash
# MODLAB-6, повтор сидов MODLAB-4 (10–19) при wd 0 со снимками — отдельной папкой, в тест не входит (эти сиды породили гипотезу).
# 1) Итог должен совпасть с gha_out/modlab4_count/count8_lsb_t13_s1*.json бит в бит (снимки только читают веса) — ожидание D6.
# 2) Описательно: снимки «выучен и потерян» у сидов 10, 11, 14, 16, 18 — что выбрали бы правила. Разведка, без вердикта.
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
{ echo "revision $(git rev-parse HEAD)"; echo "nproc $(nproc)"; } | tee "$OUT/revision.txt"
python3 kid/test_modlab6.py
python3 kid/modlab.py "$OUT" --count --mods 8 --tmax 13 --steps 100000 --seeds 10-19 --ckpt 1000 --wd 0 --par 4
python3 - "$OUT" <<'PY'
import json, sys
out = sys.argv[1]; res = {}
for s in range(10, 20):
    a = json.load(open(f"gha_out/modlab4_count/count8_lsb_t13_s{s}.json")); b = json.load(open(f"{out}/count8_lsb_t13_s{s}.json"))
    res[s] = {"final_equal": a["final"] == b["final"], "curve_equal": a["curve"] == b["curve"]}
    print(f"сид {s}: итог совпал {res[s]['final_equal']}, кривая совпала {res[s]['curve_equal']}")
json.dump({"by_seed": res, "all_final_equal": all(v["final_equal"] for v in res.values())}, open(f"{out}/repro_check.json", "w"), ensure_ascii=False, indent=1)
print("D6: итоги всех 10 сидов совпали бит в бит:", all(v["final_equal"] for v in res.values()))
PY
python3 kid/modlab.py "$OUT" --summary
