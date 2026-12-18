#!/bin/bash
# REG32-01, сухой прогон (замысел, 16.12.2026; план — experiments/2026-12-16_REG32-01/README.md): самопроверка kid/reg32.py на раннере
# и по одной короткой жизни каждой ветви (сид 89 — не входит ни в пилот 90–99, ни в тест), 3000 шагов, H 210:
# цепочка от чисел до json и время шага для плана пилота. Не опыт: числа точности здесь ничего не решают.
set -euo pipefail
OUT="$1"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 TMPDIR="$(mktemp -d)"
python3 kid/reg32.py --selftest > "$OUT/selftest.txt" 2>&1 || { echo "самопроверка не прошла"; cat "$OUT/selftest.txt"; exit 1; }
tail -1 "$OUT/selftest.txt"
date -u +"жизни с %H:%M:%S UTC"
for arm in base reg regshuf regb; do python3 kid/reg32.py "$OUT/runs" --arm $arm --seeds 89-89 --steps 3000 > "$OUT/$arm.txt" 2>&1 & done
wait
date -u +"конец %H:%M:%S UTC"
cat "$OUT"/base.txt "$OUT"/reg.txt "$OUT"/regshuf.txt "$OUT"/regb.txt
python3 - "$OUT" <<'PY'
import json, sys, glob
for f in sorted(glob.glob(sys.argv[1] + "/runs/*.json")):
    d = json.load(open(f)); print(f.split("/")[-1], "шаг, мс:", round(1000 * d["seconds"] / d["steps"], 2), "головы:", d.get("heads"), "свои метки:", d.get("tgt_own"),
                                  "пробник a0…a6:", [d["probe"][f"a{k}"]["acc"] for k in range(7)], "b mod 7:", d["probe"]["bmod7"]["acc"])
PY
