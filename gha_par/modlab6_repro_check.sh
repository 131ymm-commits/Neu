#!/bin/bash
# MODLAB-6: откуда расхождение повтора с MODLAB-4 (D6 не сбылось: у сидов 10, 11, 12, 14, 16, 18 итог не совпал, у 13, 15, 17, 19 — бит в бит).
# Версия (не проверена): код тот же по потоку чисел, различие — в арифметике машины (процессор, сборка BLAS, версия numpy).
# На одной машине, сиды 10–14: (а) код MODLAB-4 (коммит 56ec6a31) без снимков, (б) нынешний код без снимков, (в) нынешний код со снимками раз в 1000.
# (а) = (б) = (в) бит в бит — снимки и новый код обучение не меняют; (а) ≠ архив MODLAB-4 или (в) ≠ gha_out/modlab6_repro — тот же код на другой машине
# считает иначе. Печатает процессор и сборку numpy. Разведка, без вердикта; сиды 10–19 породили гипотезу и в тест не входят.
set -euo pipefail
OUT="$(realpath "$1")"
pip install -q numpy
python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0]); numpy.show_config()" 2>&1 | head -40
{ echo "revision $(git rev-parse HEAD)"; echo "nproc $(nproc --all)"; lscpu | grep -i "model name"; python3 -c "import numpy; print('numpy', numpy.__version__)"; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
W=$(mktemp -d); git archive 56ec6a31 kid | tar -x -C "$W"
mkdir -p "$OUT/old" "$OUT/new" "$OUT/new_ckpt"
( cd "$W" && python3 kid/modlab.py "$OUT/old" --count --mods 8 --tmax 13 --steps 100000 --seeds 10-14 --par 2 ) &
python3 kid/modlab.py "$OUT/new" --count --mods 8 --tmax 13 --steps 100000 --seeds 10-14 --par 2 &
wait
python3 kid/modlab.py "$OUT/new_ckpt" --count --mods 8 --tmax 13 --steps 100000 --seeds 10-14 --ckpt 1000 --par 4
python3 - "$OUT" <<'PY'
import json, os, sys
out = sys.argv[1]; res = {}
same = lambda a, b: a["final"] == b["final"] and a["curve"] == b["curve"]
sol = lambda r: min(r["final"][f"acc{L}"] for L in range(17, 29)) >= .9
for s in range(10, 15):
    f = f"count8_lsb_t13_s{s}.json"; arc = json.load(open(f"gha_out/modlab4_count/{f}")); rep = json.load(open(f"gha_out/modlab6_repro/{f}"))
    o, n, c = (json.load(open(os.path.join(out, d, f))) for d in ("old", "new", "new_ckpt"))
    res[s] = {"old=new": same(o, n), "new=new_ckpt": same(n, c), "old=archive_modlab4": same(o, arc), "new_ckpt=modlab6_repro": same(c, rep),
              "solved_17_28": {"archive_modlab4": sol(arc), "modlab6_repro": sol(rep), "old": sol(o), "new": sol(n), "new_ckpt": sol(c)}}
    print(s, res[s])
json.dump(res, open(os.path.join(out, "check.json"), "w"), ensure_ascii=False, indent=1)
PY
