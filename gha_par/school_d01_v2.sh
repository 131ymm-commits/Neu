#!/bin/bash
# Школа Ноя: пересчёт сводки учебного дня 1 кодом после раунда SCHOOL р1 (README §8: ворота второй редакции, смена предмета,
# причины открытия уроков). День 1 шёл со сводкой первой редакции. Опора ворот v2 — мозг на телефоне kid6 (gha_out/kid6_grow/state),
# он же начало дня 1. Прежние поля сводки должны совпасть с gha_out/school_d01/summary.json: наборы и код мер те же
# (разные машины раннера могут дать другие младшие разряды — печатается наибольшая разница, ERRORS № 406).
set -euo pipefail
OUT="$1"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 NOAH_SUBJ=1 NOAH_GROWS=29:30
gunzip -c gha_out/school_d01/log.jsonl.gz > "$OUT/log.jsonl"
python3 kid/school_read.py gha_out/kid6_grow/state gha_out/school_d01/state "$OUT/log.jsonl" --ref gha_out/kid6_grow/state --json "$OUT/summary.json" | tee "$OUT/summary.txt"
rm -f "$OUT/log.jsonl"
python3 - "$OUT/summary.json" gha_out/school_d01/summary.json <<'P' | tee "$OUT/same_as_day1.txt"
import json, sys
new, old = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
worst = [0.0, ""]
def cmp(a, b, path):
    if isinstance(b, dict):
        for k in b: cmp(a.get(k) if isinstance(a, dict) else None, b[k], path + "/" + str(k))
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b): worst[:] = [float("inf"), path + " (длина)"]; return
        for i, (x, y) in enumerate(zip(a, b)): cmp(x, y, path + f"[{i}]")
    elif isinstance(b, (int, float)) and not isinstance(b, bool) and isinstance(a, (int, float)) and not isinstance(a, bool):
        d = abs(a - b)
        if d > worst[0]: worst[:] = [d, path]
    elif a != b: worst[:] = [float("inf"), path + f" ({a!r} против {b!r})"]
cmp(new, old, "")
print("прежние поля сводки дня 1: наибольшая разница", worst[0], "в", worst[1] or "—")
P
