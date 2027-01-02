#!/bin/bash
# SOCIAL-2, пилот (14.12.2026; слова автора: «Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму»).
# Бюджет M, сид 12 (вне 0–11), 30 000 шагов, проверка каждые 2 500; все 10 ступеней по 4 одновременно. Зачем: динамика (учится ли ступень)
# и время шага на раннере для разбивки основных заданий. Устройство, ожидания L1–L16 и план пилота — docs/2026-12-14_kid_social.md (до пилота).
set -euo pipefail
OUT="$(realpath "$1")"; export OUT
pip install -q numpy
{ echo "numpy $(python3 -c 'import numpy; print(numpy.__version__)')"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 SOC_EVERY=2500
python3 kid/test_levels.py | tee "$OUT/test_levels.txt"
python3 kid/levels_read.py --selftest | tee "$OUT/selftest.txt"
printf '%s\n' swarm10 swarm clone talk cut cells cellsd cellscut cellsh solo | xargs -P 4 -I{} sh -c 'python3 kid/levels.py {} M 12 12 "$OUT" 30000 > "$OUT/{}.log" 2>&1 || echo "СБОЙ {}"'
python3 - "$OUT" <<'PY' | tee "$OUT/pilot.txt"
import glob, json, os, sys
import numpy as np
print("ступень   бюдж   H  мс/шаг (с проверками)  ≈ мин на 300 000 шагов | точность на длинах 1–7 по точкам (каждые 2 500 шагов)")
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*_s12.json"))):
    d = json.load(open(f)); c = d["curve"]; ms = c[-1]["sec"] / d["steps"] * 1e3; fin = c[-1]
    bad = any(not np.isfinite(np.mean(x["in"])) for x in c)
    print(f'{d["arm"]:9s} {d["budget"]:4s} {d["H"]:3d} {ms:8.2f} {ms * 300 / 60:8.1f}  | ' + " ".join(f'{np.mean(x["in"]):.3f}' for x in c) + (" NaN!" if bad else ""))
    print("          последняя точка: " + ", ".join(f"{k} {np.mean(v):.3f}" for k, v in fin.items() if k.startswith(("in", "ood")) and isinstance(v, list)))
PY
