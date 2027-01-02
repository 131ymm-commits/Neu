"""Калибровка одной линии опытов против остальной программы — по правилу заголовка journal/SELF_CALIBRATION.md.
python3 tools/calib_split.py KIDLAB-01 [--json out.json]
Линия — строки ROWS из tools/self_calibration.py, чья метка начинается с данного префикса.
Правило заголовка: строки с исходом 0 или 1, без записанных «(после пилота)», S2 ×5 (self_calibration.expand).
Записанные после пилота — отдельным блоком, как в заголовке (PREREG-PRECOND-01 §5).
По каждой метке линии — tools/calib_by_exp.py (все строки метки с исходом, включая записанные после пилота) и число записанных после пилота.
Сверка с заголовком — по множеству строк, а не по их числу (находка 19 проверяющего, KID-SYNTH р1: две ошибки гасили друг друга)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from self_calibration import ROWS, expand
from calib_by_exp import calib

POST = '(после пилота)'


def stats(rows):
    n = len(rows)
    if not n: return {"строк с исходом": 0}
    b = sum((p - o) ** 2 for p, o in rows) / n; c = sum(p for p, _ in rows) / n; h = sum(o for _, o in rows) / n
    return {"строк с исходом": n, "сбылось": sum(o for _, o in rows), "Брайер": round(b, 4),
            "средняя уверенность": round(c, 4), "доля сбывшихся": round(h, 4), "самообман": round(c - h, 4)}


def split(prefix, rows=None):
    rows = ROWS if rows is None else rows
    E = [r for r in rows for _ in range(5 if r[0] == 'S2' else 1)] if rows is not ROWS else list(expand())
    bad = [r for r in E if r[5] not in (None, 0, 1)]
    assert not bad, f"исход вне {{0, 1, None}}: {len(bad)} строк — правило заголовка их не описывает"
    done = [r for r in E if r[5] is not None and not r[6].startswith(POST)]
    post = [r for r in E if r[5] is not None and r[6].startswith(POST)]
    line = [r for r in done if r[0].startswith(prefix)]
    # та же линия, собранная прямо из ROWS (у линии нет S2): множества строк должны совпасть
    raw = [r for r in rows if r[0].startswith(prefix) and r[5] in (0, 1) and not r[6].startswith(POST)]
    assert sorted(map(repr, line)) == sorted(map(repr, raw)), "строки линии по правилу заголовка и прямо из ROWS расходятся"
    labels = []
    for r in rows:
        if r[0].startswith(prefix) and r[5] is not None and r[0] not in labels: labels.append(r[0])
    per = []
    for l in labels:
        c = calib(l) if rows is ROWS else {"опыт": l}
        c["записанных после пилота"] = sum(1 for r in rows if r[0] == l and r[5] in (0, 1) and r[6].startswith(POST))
        per.append(c)
    return {"источник": "tools/calib_split.py " + prefix + " (ROWS из tools/self_calibration.py; по меткам — tools/calib_by_exp.py)",
            "опыты": per,
            "линия": stats([(r[4], r[5]) for r in line]),
            "линия, записанные после пилота": stats([(r[4], r[5]) for r in post if r[0].startswith(prefix)]),
            "остальная программа": stats([(r[4], r[5]) for r in done if not r[0].startswith(prefix)]),
            "остальная программа, записанные после пилота": stats([(r[4], r[5]) for r in post if not r[0].startswith(prefix)]),
            "вся программа": stats([(r[4], r[5]) for r in done])}


def murphy(rows):
    """Разложение Мёрфи по точным p: Брайер = REL − RES + UNC."""
    g = {}
    for p, o in rows: g.setdefault(p, []).append(o)
    n = len(rows); ob = sum(o for _, o in rows) / n
    rel = sum(len(v) * (p - sum(v) / len(v)) ** 2 for p, v in g.items()) / n
    res = sum(len(v) * (sum(v) / len(v) - ob) ** 2 for v in g.values()) / n
    return {"REL": round(rel, 4), "RES": round(res, 4), "UNC": round(ob * (1 - ob), 4)}


def boot(prefix, n=4000, seed=20261215):
    """Линия против остальной программы по правилу заголовка: разложение Мёрфи и кластерный бутстреп по меткам опытов
    (опыт — кластер; оценка Монте-Карло, процентильный 95 % интервал)."""
    import random
    done = [r for r in expand() if r[5] is not None and not r[6].startswith(POST)]
    cl = lambda rr: list({l: [(r[4], r[5]) for r in rr if r[0] == l] for l in dict.fromkeys(r[0] for r in rr)}.values())
    A = cl([r for r in done if r[0].startswith(prefix)]); B = cl([r for r in done if not r[0].startswith(prefix)])
    br = lambda x: sum((p - o) ** 2 for p, o in x) / len(x); sd = lambda x: sum(p - o for p, o in x) / len(x)
    fa = [x for c in A for x in c]; fb = [x for c in B for x in c]
    rng = random.Random(seed); db, ds = [], []
    for _ in range(n):
        a = [x for c in (rng.choice(A) for _ in A) for x in c]; b = [x for c in (rng.choice(B) for _ in B) for x in c]
        db.append(br(a) - br(b)); ds.append(sd(a) - sd(b))
    db.sort(); ds.sort(); q = lambda v, t: round(v[int(t * len(v))], 4)
    return {"кластеров (опытов)": [len(A), len(B)], "повторов": n, "сид": seed,
            "Мёрфи, линия": murphy(fa), "Мёрфи, остальная программа": murphy(fb),
            "разность Брайера": [round(br(fa) - br(fb), 4), q(db, .025), q(db, .975)],
            "разность самообмана": [round(sd(fa) - sd(fb), 4), q(ds, .025), q(ds, .975)]}


if __name__ == "__main__":
    a = sys.argv[1:]; out = None
    if "--json" in a: i = a.index("--json"); out = a[i + 1]; a = a[:i] + a[i + 2:]
    R = split(a[0]); R["линия против остальной программы"] = boot(a[0])
    for k in ("линия", "линия, записанные после пилота", "остальная программа", "остальная программа, записанные после пилота", "вся программа",
              "линия против остальной программы"):
        print(k, json.dumps(R[k], ensure_ascii=False))
    if out: json.dump(R, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
