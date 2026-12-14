"""Сверка телефона (apps/phone/index.html) с Python (kid/kid2.py, kid/gru.py) на заглушке — случайные веса, без настоящих данных.
Что проверяется:
  1. правда всех задач: JS против kid2.FAM на числах длиной 1–13 и на краевых парах (ERRORS № 404: (a·b) mod 10 на 10-значных);
  2. ответы и градиент JS против Python — для чтения от младшей (lsb) и от старшей (msb, как kid2.orient) цифры;
  3. сон «новые числа» (dreamfresh): та же задача и длина, числа ровно этой длины, правда от кода;
  4. прежний мозг (lsb, без новых полей): день на телефоне — веса бит в бит как у прежней версии страницы (по умолчанию — из коммита 4d31c97e);
  5. новый мозг msb + dreamfresh: день проходит, в памяти дня задача и длина без чисел, в состоянии записаны порядок и сон;
  6. состояние, выросшее в другом порядке чтения, не подхватывается; без сервера — порядок линии ORD0.
python3 kid/test_phone_js.py [--old старая_index.html]"""
import base64, json, os, subprocess, sys, tempfile
os.environ.update(KID_CELL="gru", KID_LEN="7")
for k in ("KID_ORDER", "KID_DREAMFRESH", "KID_EMA"): os.environ.pop(k, None)
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import numpy as np
import kid2, gru

HTML = os.path.join(ROOT, "apps/phone/index.html"); HARN = os.path.join(HERE, "phone_harness.js"); OLD_COMMIT = "4d31c97e"
TMP = tempfile.mkdtemp(prefix="phone_js_")


def node(html, brain, task):
    tp, op = os.path.join(TMP, "task.json"), os.path.join(TMP, "out.json")
    json.dump(task, open(tp, "w")); r = subprocess.run(["node", HARN, html, brain, tp, op], capture_output=True, text=True, timeout=600)
    assert r.returncode == 0, r.stderr[-2000:]
    return json.load(open(op))


def export(net, name, order=None, df=0, day=5, stage=None):
    """Мозг через настоящий kid/export_phone2.py: state.npz + meta.json -> brain.json."""
    st = os.path.join(TMP, name); os.makedirs(st, exist_ok=True)
    np.savez(os.path.join(st, "state.npz"), **{f"kid.{k}": v for k, v in net.p.items()})
    meta = {"world": 2, "day": day, "stage": kid2.F - 1 if stage is None else stage}
    if order: meta.update(order=order, dreamfresh=df, ema=0.)
    json.dump(meta, open(os.path.join(st, "meta.json"), "w")); out = os.path.join(TMP, name + ".json")
    subprocess.run([sys.executable, os.path.join(HERE, "export_phone2.py"), st, out], check=True, capture_output=True)
    return out


def decode(X):
    T, n, _ = X.shape; a = np.zeros(n, np.int64); b = np.zeros(n, np.int64)
    for t in range(T): a += X[t, :, :10].argmax(1).astype(np.int64) * 10 ** t; b += X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** t
    return a, b, X[0, :, 20:].argmax(1)


def main():
    old = sys.argv[sys.argv.index("--old") + 1] if "--old" in sys.argv else None
    import re; page = open(HTML, encoding="utf-8").read(); KEY = re.search(r"KEY='([^']+)'", page).group(1); ORD0 = re.search(r"ORD0='(\w+)'", page).group(1)
    DF0 = int(re.search(r"DF0=(\d)", page).group(1))
    if old is None:
        old = os.path.join(TMP, "old.html"); open(old, "w").write(subprocess.run(["git", "-C", ROOT, "show", f"{OLD_COMMIT}:apps/phone/index.html"], check=True, capture_output=True, text=True).stdout)
    net = gru.GRU(np.random.default_rng(7)); net.p["Wo"] *= 4  # заглушка: случайные веса; Wo крупнее, чтобы ответы не были почти равномерными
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
            (1234567891, 1987654321), (3000000007, 7000000003), (7777777777, 1), (1000000000, 999999999), (9876543210123, 1234567890987)]
    truth = [[a, b, f] for a, b in edge for f in range(kid2.F)]
    for X, _ in groups:
        a, b, _f = decode(X); truth += [[int(aa), int(bb), f] for aa, bb in zip(a, b) for f in range(kid2.F)]
    dream_in = [{"f": 5, "T": 4, "w": 1, "pr": 1}, {"f": 7, "T": 10, "w": 1, "pr": 1}, {"f": 23, "T": 1, "w": 1, "pr": 1}, {"f": 6, "T": 7, "w": 1, "pr": 1},
                {"xs": [[1, 11, 20]], "y": 1, "w": 1, "pr": 1}]
    bl, bm = export(net, "lsb"), export(net, "msb", order="msb", df=1)
    res = {}
    for order, brain in (("lsb", bl), ("msb", bm)):
        o = node(HTML, brain, {"cases": cases, "truth": truth, "dream": dream_in})
        assert o["order"] == order and o["df"] == (1 if order == "msb" else 0) and o["key"] == KEY, (o["order"], o["df"], o["key"])
        # 1. правда
        assert len(o["names"]) == kid2.F and o["names"] == [n for n, _ in kid2.FAM], ("имена задач", o["names"])
        bad = [(a, b, f, y) for (a, b, f), y in zip(truth, o["truth"]) if kid2.FAM[f][1](a, b) != y]
        assert not bad, ("правда JS != Python", bad[:5])
        assert all(yj == c["y"] for yj, c in zip(o["y"], cases)), "правда на примерах"
        # 2. ответы и градиент
        kid2.ORDER = order; pn = kid2.orient(gru.GRU(np.random.default_rng(0))); kid2.ORDER = "lsb"  # orient читает ORDER при вызове
        pn.p = {k: v.copy() for k, v in net.p.items()}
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
        res[order] = {"max_dP": dP, "max_rel_grad": dg}
    # 4. прежний мозг: день бит в бит как в прежней странице (кроме меры на 10-значных — там исправлена правда (a·b) mod 10, № 404)
    on, oo = node(HTML, bl, {"days": 1}), node(old, bl, {"days": 1})
    assert on["p"] == oo["p"], "день прежнего мозга: веса разошлись с прежней страницей"
    for x, y in zip(on["log"], oo["log"]):
        assert {k: v for k, v in x.items() if k != "ood"} == {k: v for k, v in y.items() if k != "ood"}, "журнал дня разошёлся"
    sn, so = json.loads(on["store"][KEY]), json.loads(oo["store"][oo["key"]])
    assert sn.pop("order") == "lsb" and sn.pop("df") == 0 and sn["p"] == so["p"] and sn["day"] == so["day"] == 1
    assert on["mem"][0] == oo["mem"][0] == "pr,w,xs,y" and on["memN"] == oo["memN"] == 1008  # день: 63 пачки по 16 (DAY 1000, B 16)
    ood_new, ood_old = on["log"][-1]["ood"], oo["log"][-1]["ood"]
    # 5. новый мозг msb + dreamfresh: день
    om = node(HTML, bm, {"days": 1})
    st = json.loads(om["store"][KEY])
    assert om["mem"][0] == "T,f,pr,w" and om["memN"] == 1008 and st["order"] == "msb" and st["df"] == 1 and st["day"] == 1 and om["p"] != on["p"]
    assert "от старшей" in om["who"] and "новые числа" in om["who"] and "от младшей" in on["who"]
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
    print(json.dumps({"ok": True, **res, "truth_checked": len(truth), "day_old_brain": "веса бит в бит", "ood_day1_new_vs_old": [ood_new, ood_old], "key": KEY, "ord0": ORD0, "df0": DF0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
