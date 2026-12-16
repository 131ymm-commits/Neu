"""Сверка телефона (apps/phone/index.html) с Python (kid/kid2.py, kid/gru.py) на заглушке — случайные веса, без настоящих данных.
Что проверяется:
  1. правда всех задач: JS против kid2.FAM на числах длиной 1–13 и на краевых парах (ERRORS № 404: (a·b) mod 10 на 10-значных);
  2. ответы и градиент JS против Python — для чтения от младшей (lsb) и от старшей (msb, как kid2.orient) цифры;
  3. сон «новые числа» (dreamfresh): та же задача и длина, числа ровно этой длины, правда от кода;
  4. прежний мозг (lsb, без новых полей): день на телефоне — веса бит в бит как у прежней версии страницы (по умолчанию — из коммита 4d31c97e);
  5. новый мозг msb + dreamfresh: день проходит, в памяти дня задача и длина без чисел, в состоянии записаны порядок и сон;
  6. состояние, выросшее в другом порядке чтения, не подхватывается; без сервера — порядок линии ORD0;
  7. kid6 (14.12.2026): 29 задач (KID_TASKS=matmul — правда задач матриц в п. 1) и мозг на 180 нейронов: ответы и градиент как в Python,
     день на телефоне идёт, H хранится в состоянии и возвращается без сервера. Прежние страницы (п. 4) — с мозгом прежней линии (24 задачи, H 90):
     у новой страницы входы новых задач дорастают нулями и не учатся, поэтому сравниваются строки прежних задач.
  8. школа Ноя (16.12.2026): страница знает 35 задач (предмет 1, kid/subjects.py) — запуск с NOAH_SUBJ=1, тогда Python берёт те же 35
     (kid/noah.py); без NOAH_SUBJ имена задач страницы и Python расходятся (35 против 29), и сверка падает на п. 1.
  9. Г5 на самом мозге (README школы §8.9; 16.12.2026): --brain <папка состояния> — веса выгружаются настоящим export_phone2.py,
     ответы и градиент JS против Python на этих весах (задачи, которые мозг знает: входов − 20; длины 1–13), строки входов
     задач сверх знаний мозга получают нулевой градиент; день на телефоне идёт, H и число задач мозга (nb) хранятся, урок
     за пределом nb не открывается.
NOAH_SUBJ=1 python3 kid/test_phone_js.py [--old старая_index.html] [--brain папка_состояния]"""
import base64, json, os, subprocess, sys, tempfile
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul")
for k in ("KID_ORDER", "KID_DREAMFRESH", "KID_EMA"): os.environ.pop(k, None)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import numpy as np
import kid2, gru
if os.environ.get("NOAH_SUBJ"): import noah  # школа Ноя (16.12.2026): NOAH_SUBJ=n — задачи n предметов kid/subjects.py дописываются к 29 (kid/noah.py)

HTML = os.path.join(ROOT, "apps/phone/index.html"); HARN = os.path.join(HERE, "phone_harness.js"); OLD_COMMIT = "4d31c97e"; OLD_MSB = "0b3f44e1"  # страница kid5
IN24 = 20 + 24  # входы прежних линий мозга: 20 цифр + 24 задачи
TMP = tempfile.mkdtemp(prefix="phone_js_")


def node(html, brain, task):
    tp, op = os.path.join(TMP, "task.json"), os.path.join(TMP, "out.json")
    json.dump(task, open(tp, "w")); r = subprocess.run(["node", HARN, html, brain, tp, op], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.load(open(op))


def export(p, name, order=None, df=0, day=5, stage=None):
    """Мозг через настоящий kid/export_phone2.py: state.npz + meta.json -> brain.json. p — веса GRU (словарь)."""
    st = os.path.join(TMP, name); os.makedirs(st, exist_ok=True)
    np.savez(os.path.join(st, "state.npz"), **{f"kid.{k}": v for k, v in p.items()})
    meta = {"world": 2, "day": day, "stage": kid2.F - 1 if stage is None else stage}
    if order: meta.update(order=order, dreamfresh=df, ema=0.)
    json.dump(meta, open(os.path.join(st, "meta.json"), "w")); out = os.path.join(TMP, name + ".json")
    subprocess.run([sys.executable, os.path.join(HERE, "export_phone2.py"), st, out], check=True, capture_output=True)
    return out


def page_at(commit):
    f = os.path.join(TMP, f"page_{commit}.html")
    open(f, "w").write(subprocess.run(["git", "-C", ROOT, "show", f"{commit}:apps/phone/index.html"], check=True, capture_output=True, text=True).stdout)
    return f


def rows24(pb, H=90):
    """Веса из base64 (float32); у Wz, Wr, Wn — только строки прежних 24 задач (первые IN24·H чисел: строки идут подряд)."""
    out = {}
    for k, v in pb.items():
        a = np.frombuffer(base64.b64decode(v), "<f4"); out[k] = a[:IN24 * H].tolist() if k in ("Wz", "Wr", "Wn") else a.tolist()
    return out


def decode(X):
    T, n, _ = X.shape; a = np.zeros(n, np.int64); b = np.zeros(n, np.int64)
    for t in range(T): a += X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t; b += X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t
    return a, b, X[0, :, 20:].argmax(1)


def real_brain(st):
    """Г5 на самом выгружаемом мозге (п. 9): сами веса из state, как выгрузка; сверка JS с Python и день на телефоне."""
    z = np.load(os.path.join(st, "state.npz")); meta = json.load(open(os.path.join(st, "meta.json")))
    KEYS = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")
    H, IN = z["kid.Uz"].shape[0], z["kid.Wz"].shape[0]; nb = IN - 20; order = meta.get("order", "lsb")
    assert 0 < nb <= kid2.F, ("мозг знает задач больше, чем страница", nb, kid2.F)
    out = os.path.join(TMP, "real_brain.json")
    subprocess.run([sys.executable, os.path.join(HERE, "export_phone2.py"), st, out], check=True, capture_output=True)
    rng = np.random.default_rng(11); groups, cases, W = [], [], []
    for T in (1, 2, 3, 5, 7, 10, 13):  # только задачи, которые мозг знает: у страницы входы прочих задач — нулевые строки
        fams = [int(f) for f in rng.integers(0, nb, 16)]; groups.append(kid2.batch(rng, fams, nd=T))
    for X, Y in groups:
        a, b, f = decode(X); w = (1 + 2 * rng.random(len(Y))).astype(np.float32); W.append(w)
        cases.append({"T": int(X.shape[0]), "items": [[int(aa), int(bb), int(ff)] for aa, bb, ff in zip(a, b, f)], "y": [int(v) for v in Y], "w": [float(v) for v in w]})
    kid2.H = H
    o = node(HTML, out, {"cases": cases})
    assert o["order"] == order, ("порядок чтения", o["order"], order)
    kid2.ORDER = order; pn = kid2.orient(gru.GRU(np.random.default_rng(0))); kid2.ORDER = "lsb"
    pn.p = {k: z[f"kid.{k}"].astype("<f4").astype(np.float64) for k in KEYS}  # выгрузка — float32
    dP = dg = 0.; zero = True
    for (X, Y), w, Pj, gj in zip(groups, W, o["P"], o["g"]):
        Xs = X[:, :, :IN]; _, P = pn.fwd(Xs); dP = max(dP, float(np.abs(np.array(Pj) - P).max()))
        g, _ = pn.grads(Xs, Y, w); num = den = 0.
        for k, v in g.items():
            a = np.array(gj[k])
            if k in ("Wz", "Wr", "Wn"): zero &= not np.any(a[IN * H:]); a = a[:IN * H]  # строки идут подряд
            num += float(((a.reshape(v.shape) - v) ** 2).sum()); den += float((v ** 2).sum())
        dg = max(dg, (num / den) ** .5)
    assert dP < 1e-4 and dg < 1e-4 and zero, ("Г5 на мозге: ответы, градиент, нулевые строки", dP, dg, zero)
    o2 = node(HTML, out, {"days": 1}); sv = json.loads(o2["store"][o2["key"]])
    assert sv["H"] == H and sv["day"] == 1 and f"нейронов {H}" in o2["who"] and len(o2["log"]) == 1, ("Г5 на мозге: день", sv.get("H"), sv.get("day"), o2["who"])
    assert sv.get("nb") == nb and sv["stage"] <= nb - 1, ("Г5 на мозге: число задач мозга и урок", sv.get("nb"), sv.get("stage"), nb)
    kid2.H = 90
    return {"H": H, "inputs": IN, "tasks": nb, "order": order, "day": meta["day"], "stage": meta["stage"], "max_dP": dP, "max_rel_grad": dg,
            "phone_day": {"stage": sv["stage"], "ood": o2["log"][-1]["ood"], "ig": o2["log"][-1]["ig"]}}


def main():
    old = sys.argv[sys.argv.index("--old") + 1] if "--old" in sys.argv else None
    import re; page = open(HTML, encoding="utf-8").read(); KEY = re.search(r"KEY='([^']+)'", page).group(1); ORD0 = re.search(r"ORD0='(\w+)'", page).group(1)
    DF0 = int(re.search(r"DF0=(\d)", page).group(1))
    if old is None: old = page_at(OLD_COMMIT)
    net = gru.GRU(np.random.default_rng(7)); net.p["Wo"] *= 4  # заглушка: случайные веса; Wo крупнее, чтобы ответы не были почти равномерными
    kid2.H = 180; net180 = gru.GRU(np.random.default_rng(8)); net180.p["Wo"] *= 4; kid2.H = 90  # мозг kid6: 180 нейронов
    rng = np.random.default_rng(3); groups = []
    for T in (1, 2, 3, 5, 7, 10, 13):  # числа ровно длины T, как проверки и сон
        fams = [int(f) for f in rng.integers(0, kid2.F, 16)]; X, Y = kid2.batch(rng, fams, nd=T); groups.append((X, Y))
    for _ in range(4):  # день: длина 1–7, числа с ведущими нулями
        fams = [int(f) for f in rng.integers(0, kid2.F, 16)]; X, Y = kid2.batch(rng, fams); groups.append((X, Y))
    cases, W = [], []
    for X, Y in groups:
        a, b, f = decode(X); w = (1 + 2 * rng.random(len(Y))).astype(np.float32); W.append(w)
        assert all(kid2.FAM[int(ff)][1](int(aa), int(bb)) == int(yy) for aa, bb, ff, yy in zip(a, b, f, Y)), "decode"
        cases.append({"T": int(X.shape[0]), "items": [[int(aa), int(bb), int(ff)] for aa, bb, ff in zip(a, b, f)], "y": [int(v) for v in Y], "w": [float(v) for v in w]})
    edge = [(0, 0), (7, 0), (0, 5), (77, 7), (12321, 121), (1000, 10), (99999, 99999), (2, 3), (13, 13), (9999999999, 9999999999),
            (1234567891, 1987654321), (3000000007, 7000000003), (7777777777, 1), (1000000000, 999999999), (9876543210123, 1234567890987),
            (1999999999999, 5), (9111111111111, 6)]  # SCHOOL р1 № 16: наименьшая и наибольшая цифра в разряде 12 — обрезка «место ≤ 9»
    truth = [[a, b, f] for a, b in edge for f in range(kid2.F)]
    for X, _ in groups:
        a, b, _f = decode(X); truth += [[int(aa), int(bb), f] for aa, bb in zip(a, b) for f in range(kid2.F)]
    dream_in = [{"f": 5, "T": 4, "w": 1, "pr": 1}, {"f": 7, "T": 10, "w": 1, "pr": 1}, {"f": 23, "T": 1, "w": 1, "pr": 1}, {"f": 6, "T": 7, "w": 1, "pr": 1},
                {"xs": [[1, 11, 20]], "y": 1, "w": 1, "pr": 1}]
    bl, bm, b180 = export(net.p, "lsb"), export(net.p, "msb", order="msb", df=1), export(net180.p, "msb180", order="msb", df=1)
    res = {}
    for label, order, brain, nt, H in (("lsb", "lsb", bl, net, 90), ("msb", "msb", bm, net, 90), ("msb_H180", "msb", b180, net180, 180)):
        kid2.H = H
        o = node(HTML, brain, {"cases": cases, "truth": truth, "dream": dream_in})
        assert o["order"] == order and o["df"] == (1 if order == "msb" else 0) and o["key"] == KEY, (o["order"], o["df"], o["key"])
        # 1. правда
        assert len(o["names"]) == kid2.F and o["names"] == [n for n, _ in kid2.FAM], ("имена задач", o["names"])
        bad = [(a, b, f, y) for (a, b, f), y in zip(truth, o["truth"]) if kid2.FAM[f][1](a, b) != y]
        assert not bad, ("правда JS != Python", bad[:5])
        assert all(yj == c["y"] for yj, c in zip(o["y"], cases)), "правда на примерах"
        # 2. ответы и градиент
        kid2.ORDER = order; pn = kid2.orient(gru.GRU(np.random.default_rng(0))); kid2.ORDER = "lsb"  # orient читает ORDER при вызове
        pn.p = {k: v.copy() for k, v in nt.p.items()}
        dP = dg = 0.
        for (X, Y), w, c, Pj, gj, xs in zip(groups, W, cases, o["P"], o["g"], o["xs"]):
            Xo = X[::-1] if order == "msb" else X
            exp_xs = [[[int(np.argmax(Xo[t, i, :10])), 10 + int(np.argmax(Xo[t, i, 10:20])), 20 + int(np.argmax(Xo[t, i, 20:]))] for t in range(X.shape[0])] for i in range(X.shape[1])]
            assert xs == exp_xs, "порядок цифр JS != Python"
            _, P = pn.fwd(X); dP = max(dP, float(np.abs(np.array(Pj) - P).max()))
            g, _ = pn.grads(X, Y, w); num = sum(float(((np.array(gj[k]).reshape(v.shape) - v) ** 2).sum()) for k, v in g.items())
            den = sum(float((v ** 2).sum()) for v in g.values()); dg = max(dg, (num / den) ** .5)
        assert dP < 1e-4 and dg < 1e-4, (order, dP, dg)
        # 3. сон
        for mm, d in zip(dream_in, o["dream"]):
            if "xs" in mm: assert d == "same", d; continue
            T = mm["T"]; a, b = d["a"], d["b"]
            assert len(d["xs"]) == T and 10 ** (T - 1) <= a < 10 ** T and 10 ** (T - 1) <= b < 10 ** T and d["w"] == 1, ("сон: длина", mm, d)
            lsb = [[a // 10 ** t % 10, 10 + b // 10 ** t % 10, 20 + mm["f"]] for t in range(T)]
            assert d["xs"] == (lsb[::-1] if order == "msb" else lsb) and d["y"] == kid2.FAM[mm["f"]][1](a, b), ("сон: цифры или правда", mm, d)
        res[label] = {"max_dP": dP, "max_rel_grad": dg}
    kid2.H = 90
    # 4. прежние линии мозга (24 задачи, H 90, урок 23): день бит в бит, как у прежних страниц — lsb против 4d31c97e (кроме меры на 10-значных:
    #    там исправлена правда (a·b) mod 10, № 404), msb + сон «новые числа» против страницы kid5 (0b3f44e1) — целиком
    p24 = {k: (v[:IN24].copy() if k in ("Wz", "Wr", "Wn") else v.copy()) for k, v in net.p.items()}
    bl24, bm24 = export(p24, "lsb24", stage=23), export(p24, "msb24", order="msb", df=1, stage=23)
    for brain, oldp, okey, cmp_ood in ((bl24, old, None, False), (bm24, page_at(OLD_MSB), "noy-kid5-msb", True)):
        on, oo = node(HTML, brain, {"days": 1}), node(oldp, brain, {"days": 1})
        assert rows24(on["p"]) == rows24(oo["p"]), "день прежнего мозга: веса разошлись с прежней страницей"
        assert all(not any(np.frombuffer(base64.b64decode(on["p"][k]), "<f4")[IN24 * 90:]) for k in ("Wz", "Wr", "Wn")), "входы новых задач должны остаться нулями"
        for x, y in zip(on["log"], oo["log"]):
            assert ({k: v for k, v in x.items() if k != "ood"} == {k: v for k, v in y.items() if k != "ood"}) and (not cmp_ood or x == y), "журнал дня разошёлся"
        sn, so = json.loads(on["store"][KEY]), json.loads(oo["store"][okey or oo["key"]])
        assert sn["H"] == 90 and rows24(sn["p"]) == rows24(so["p"]) and sn["day"] == so["day"] == 1 and sn["order"] == so.get("order", "lsb")
        assert on["mem"] == oo["mem"] and on["memN"] == oo["memN"] == 1008  # день: 63 пачки по 16 (DAY 1000, B 16)
        if not cmp_ood: ood_new, ood_old = on["log"][-1]["ood"], oo["log"][-1]["ood"]; on_lsb = on
    # 5. новый мозг msb + dreamfresh: день
    om = node(HTML, bm, {"days": 1})
    st = json.loads(om["store"][KEY])
    assert om["mem"][0] == "T,f,pr,w" and om["memN"] == 1008 and st["order"] == "msb" and st["df"] == 1 and st["day"] == 1 and om["p"] != on_lsb["p"]
    assert "от старшей" in om["who"] and "новые числа" in om["who"] and "от младшей" in on_lsb["who"]
    # 6. чужой порядок не подхватывается; свой — подхватывается; без сервера — ORD0
    bj = json.load(open(bm)); p = {k: v["d"] for k, v in bj["w"].items()}
    base = {"brainDay": 9, "stage": 3, "sd": 0, "day": 42, "log": [], "best": [0] * kid2.F, "mood": 0, "p": p}
    o1 = node(HTML, bm, {"saved": {KEY: dict(base, order="lsb", df=0)}})
    o2 = node(HTML, bm, {"saved": {KEY: dict(base, order="msb", df=1)}})
    o3 = node(HTML, bl, {"saved": {KEY: dict(base)}})  # прежнее состояние без полей порядка и прежний мозг — подхватывается, как раньше
    o4 = node(HTML, "-", {})
    assert o1["order"] == "msb" and "На телефоне: день 0" in o1["who"], (o1["who"],)
    assert o2["order"] == "msb" and "На телефоне: день 42" in o2["who"]
    assert o3["order"] == "lsb" and "На телефоне: день 42" in o3["who"]
    assert o4["order"] == ORD0 and o4["df"] == DF0 and "Сервер недоступен" in o4["status"]
    # 7. kid6: мозг на 180 нейронов — день идёт, H в состоянии, без сервера состояние возвращается с теми же весами
    o7 = node(HTML, b180, {"days": 1}); s7 = json.loads(o7["store"][KEY])
    assert s7["H"] == 180 and s7["day"] == 1 and "нейронов 180" in o7["who"] and len(o7["log"]) == 1
    assert len(np.frombuffer(base64.b64decode(o7["p"]["Uz"]), "<f4")) == 180 * 180 and len(np.frombuffer(base64.b64decode(o7["p"]["Wz"]), "<f4")) == (20 + kid2.F) * 180
    o8 = node(HTML, "-", {"saved": {KEY: s7}})
    assert "Сервер недоступен" in o8["status"] and "нейронов 180" in o8["who"] and "На телефоне: день 1" in o8["who"] and o8["p"] == o7["p"]
    res["H180_day"] = {"ood": o7["log"][-1]["ood"], "ig": o7["log"][-1]["ig"]}
    if "--brain" in sys.argv: res["brain"] = real_brain(sys.argv[sys.argv.index("--brain") + 1])  # п. 9
    print(json.dumps({"ok": True, **res, "truth_checked": len(truth), "day_old_brain": "веса бит в бит", "ood_day1_new_vs_old": [ood_new, ood_old], "key": KEY, "ord0": ORD0, "df0": DF0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
