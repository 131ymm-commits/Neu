"""Калибровка одной линии опытов против остальной программы — по правилу заголовка journal/SELF_CALIBRATION.md.
python3 tools/calib_split.py KIDLAB-01 [--json out.json]
Линия — строки ROWS из tools/self_calibration.py, чья метка начинается с данного префикса.
Правило заголовка: строки с исходом 0 или 1, без записанных «(после пилота)», S2 ×5 (self_calibration.expand).
По каждой метке линии — то же, что tools/calib_by_exp.py (ROWS без expand: у линии нет S2 и строк «(после пилота)» — проверяется assert)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from self_calibration import ROWS, expand
from calib_by_exp import calib


def stats(rows):
    n = len(rows)
    if not n: return {"строк с исходом": 0}
    b = sum((p - o) ** 2 for p, o in rows) / n; c = sum(p for p, _ in rows) / n; h = sum(o for _, o in rows) / n
    return {"строк с исходом": n, "сбылось": sum(o for _, o in rows), "Брайер": round(b, 4),
            "средняя уверенность": round(c, 4), "доля сбывшихся": round(h, 4), "самообман": round(c - h, 4)}


def split(prefix):
    done = [r for r in expand() if r[5] is not None and not r[6].startswith('(после пилота)')]
    line = [r for r in done if r[0].startswith(prefix)]
    raw = [r for r in ROWS if r[0].startswith(prefix) and r[5] in (0, 1)]
    assert len(line) == len(raw), "у линии есть строки «(после пилота)» или S2 — правило по меткам не совпадёт с заголовком"
    labels = []
    for r in line:
        if r[0] not in labels: labels.append(r[0])
    return {"источник": "tools/calib_split.py " + prefix + " (ROWS из tools/self_calibration.py; по меткам — tools/calib_by_exp.py)",
            "опыты": [calib(l) for l in labels],
            "линия": stats([(r[4], r[5]) for r in line]),
            "остальная программа": stats([(r[4], r[5]) for r in done if not r[0].startswith(prefix)]),
            "вся программа": stats([(r[4], r[5]) for r in done])}


if __name__ == "__main__":
    a = sys.argv[1:]; out = None
    if "--json" in a: i = a.index("--json"); out = a[i + 1]; a = a[:i] + a[i + 2:]
    R = split(a[0])
    for k in ("линия", "остальная программа", "вся программа"): print(k, json.dumps(R[k], ensure_ascii=False))
    if out: json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
