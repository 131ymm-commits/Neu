#!/bin/bash
# Школа Ноя: пересчёт сводки учебного дня 3 кодом после разбора SCHOOL р2 (README §8.10: EPS 1e-9 во всех сравнениях ворот второй редакции,
# освоение и на свежих наборах, уровень предмета в день ухода, полный счёт последней ступени, тень весов kid_ema).
# День 3 шёл на ревизии e491d2a7, до правок: у задачи 32 точность 4–7 минус угадывание по длинам — ровно 29/80 − 5/16 = 1/20,
# а во float 0,04999999999999999 < 0,05, и Г4 второй редакции вышел «нет». Правка EPS записана до итога дня 3 (коммит b67c6990).
# Решение о телефоне — по этой сводке (noah_phone.sh, __SUMDIR__ = gha_out/school_d03_v2). Наборы и код мер те же; прежние поля
# сравниваются со сводкой дня 3: печатается наибольшая числовая разница (разные машины раннера, ERRORS № 406) и каждое нечисловое расхождение.
set -euo pipefail
OUT="$1"
pip install -q numpy
{ python3 -c "import numpy, sys; print('numpy', numpy.__version__, 'python', sys.version.split()[0])"; echo "ядер $(nproc --all)"; lscpu | grep -m1 'Model name' || true; git rev-parse HEAD; } | tee "$OUT/revision.txt"
export KID_CELL=gru KID_LEN=7 KID_ORDER=msb KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24 NOAH_SUBJ=1 NOAH_GROWS=29:30 NOAH_FINAL=subject
gunzip -c gha_out/school_d03/log.jsonl.gz > "$OUT/log.jsonl"
python3 kid/school_read.py gha_out/school_d02/state gha_out/school_d03/state "$OUT/log.jsonl" --ref gha_out/kid6_grow/state --prev gha_out/school_d02/summary.json --json "$OUT/summary.json" | tee "$OUT/summary.txt"
rm -f "$OUT/log.jsonl"
python3 - "$OUT/summary.json" gha_out/school_d03/summary.json <<'P' | tee "$OUT/same_as_day3.txt"
import json, sys
new, old = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
worst, other = [0.0, ""], []
def cmp(a, b, path):
    if isinstance(b, dict):
        if not isinstance(a, dict): other.append(f"{path}: нет в новой сводке"); return
        for k in b:
            if k not in a: other.append(f"{path}/{k}: нет в новой сводке")
            else: cmp(a[k], b[k], path + "/" + str(k))
    elif isinstance(b, list):
        if not isinstance(a, list) or len(a) != len(b): other.append(f"{path}: другая длина"); return
        for i, (x, y) in enumerate(zip(a, b)): cmp(x, y, path + f"[{i}]")
    elif isinstance(b, (int, float)) and not isinstance(b, bool) and isinstance(a, (int, float)) and not isinstance(a, bool):
        d = abs(a - b)
        if d > worst[0]: worst[:] = [d, path]
    elif a != b: other.append(f"{path}: {a!r} против {b!r}")
cmp(new, old, "")
print("прежние поля сводки дня 3: наибольшая числовая разница", worst[0], "в", worst[1] or "—")
print("нечисловые расхождения:", len(other))
for x in other: print("  ", x)
print("новые поля:", sorted(set(new) - set(old)), "; switch:", sorted(set(new["switch"]) - set(old["switch"])))
P
