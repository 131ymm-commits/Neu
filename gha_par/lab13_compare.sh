#!/bin/bash
# KIDLAB-01: разбор волны 13 (считывание: сырые веса, тень EMA, снимок с тем же лагом; g7_msb, сиды 110–119).
# План записан до прогона: docs/2026-12-14_kid_wave13.md, «План разбора» (коммит c6604ce7). Разведка, без вердикта. kid/lab_compare.py.
set -euo pipefail
OUT="$1"
pip install -q numpy
R=gha_out/lab13_g7_msb_ema
python3 - "$R" "$OUT" <<'PY'
import glob, json, os, shutil, sys
src, out = sys.argv[1], sys.argv[2]; S = sorted(glob.glob(os.path.join(src, "summary_s*.json")))
assert len(S) == 10, f"сводок {len(S)}, ждали 10"
for v in ("raw", "ema", "lag"):
    d = os.path.join(out, v); os.makedirs(d, exist_ok=True)
    for p in S:
        s = json.load(open(p)); seed = s["seed"]
        if v != "raw": s["final"] = s["final_" + v]
        for k in ("final_ema", "final_lag"): s.pop(k, None)
        json.dump(s, open(os.path.join(d, f"summary_s{seed}.json"), "w"), ensure_ascii=False)
        shutil.copy(os.path.join(src, f"log_s{seed}.jsonl"), d)
print("сидов:", len(S), "| лаг снимка, шагов:", sorted({json.load(open(p))["lag_steps"] for p in S}))
PY
python3 kid/lab_compare.py "$OUT/repro.json" gha_out/lab11_g7_msb "$OUT/raw" --repro | tee "$OUT/repro.txt"
python3 kid/lab_compare.py "$OUT/wave13.json" "$OUT/raw" "$OUT/ema" "$OUT/lag" | tee "$OUT/wave13.txt"
python3 kid/lab_compare.py "$OUT/wave13_ema_vs_lag.json" "$OUT/lag" "$OUT/ema" | tee "$OUT/wave13_ema_vs_lag.txt"
