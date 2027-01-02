"""Калибровка по одному опыту: строки ROWS из tools/self_calibration.py с данной меткой эксперимента (первое поле).
python3 tools/calib_by_exp.py 'KIDLAB-01 SOCIAL-3' [--json out.json]
Брайер, средняя уверенность, доля сбывшихся и самообман (уверенность минус доля) — по строкам с исходом 0 или 1;
строки без исхода (None) не считаются. Числа для отчёта — из этого json (правило CLAUDE.md: каждое число — из json, `ledger.py audit`)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from self_calibration import ROWS


def calib(label):
    r = [(row[1], row[4], row[5]) for row in ROWS if row[0] == label and row[5] in (0, 1)]
    n = len(r)
    if not n: return {"опыт": label, "строк с исходом": 0}
    b = sum((p - o) ** 2 for _, p, o in r) / n; c = sum(p for _, p, _ in r) / n; h = sum(o for _, _, o in r) / n
    return {"опыт": label, "строк с исходом": n, "сбылось": sum(o for _, _, o in r), "Брайер": round(b, 4),
            "средняя уверенность": round(c, 4), "доля сбывшихся": round(h, 4), "самообман": round(c - h, 4)}


if __name__ == "__main__":
    a = sys.argv[1:]; out = None
    if "--json" in a: i = a.index("--json"); out = a[i + 1]; a = a[:i] + a[i + 2:]
    R = calib(a[0]); print(json.dumps(R, ensure_ascii=False))
    if out: json.dump(R, open(out, "w"), ensure_ascii=False, indent=1)
