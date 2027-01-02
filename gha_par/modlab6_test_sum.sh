#!/bin/bash
# MODLAB-6, разбор теста: 200 прогонов (сиды 100–199 × wd 0 и 0,05) из пяти частей gha_out/modlab6_test_0…4 в одну папку; набор прогонов
# проверяется (ровно эти сиды и плечи, второй зонд есть); сводка kid/modlab.py --summary — решения P1–P3 и описательные D1–D5.
# Ожидания записаны до прогона: docs/2026-12-14_modlab6.md, раздел «Тест: ожидания».
set -euo pipefail
OUT="$1"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
{ echo "revision $(git rev-parse HEAD)"; echo "nproc $(nproc)"; } | tee "$OUT/revision.txt"
python3 kid/test_modlab6.py
W=$(mktemp -d)
for k in 0 1 2 3 4; do cp gha_out/modlab6_test_$k/count8_lsb_t13_*.json "$W/"; done
python3 - "$W" <<'PY'
import json, glob, os, sys
R = [json.load(open(p)) for p in glob.glob(os.path.join(sys.argv[1], "count8_*.json"))]
got = sorted((r.get("wd", 0.), r["seed"]) for r in R); want = sorted((w, s) for w in (0., .05) for s in range(100, 200))
assert got == want, f"набор прогонов не тот: {len(got)} вместо 200"
assert all(r["steps"] == 100000 and r.get("tmax") == 13 and r["m"] == 8 and r.get("ckpt") == 1000 and "probe2_acc" in r["snaps"][0] for r in R), "не те настройки"
print("прогонов 200: сиды 100–199 × wd 0 и 0,05, 100 000 шагов, снимки раз в 1000, второй зонд есть")
PY
python3 kid/modlab.py "$W" --summary
cp "$W/summary.json" "$W/summary.txt" "$OUT/"
