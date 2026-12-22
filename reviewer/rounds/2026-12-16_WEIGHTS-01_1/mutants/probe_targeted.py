"""Точечные зонды живых мутантов, которых мир настоящей формы не достал (граничные случаи): исходный модуль против мутанта
на одних входах. python3 probe_targeted.py → дописывает probe_r1.json (поле targeted)."""
import importlib.util, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(HERE, "..")
os.environ.update(KID_CELL="gru", KID_ORDER="msb", KID_LEN="7")
def load(d, name):
    sys.path.insert(0, d)
    for m in ("wsym", "wdiary", "kid2", "gru", "subjects"): sys.modules.pop(m, None)
    spec = importlib.util.spec_from_file_location(name, os.path.join(d, "wdiary.py")); mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    sys.path.remove(d); return mod
O = load(os.path.join(R, "_tmp", "orig"), "W_orig")
out = {}
# K59: текущий предмет держит, прежние — нет (R = 0); дальше держат оба при R = 2
def m3f_seq(W):
    seq = iter([{"cur": .5, "old": .5}, {"cur": .505, "old": .48}, {"cur": .505, "old": .485}] + [{"cur": .5, "old": .5}] * 6 + [{"cur": .1, "old": .1}])
    o = W.accs; W.accs = lambda p, S, order: next(seq)
    try:
        pa = {g: np.zeros((4, 4)) for g in ("Uz", "Ur", "Un")}; pb = {k: np.ones((4, 4), np.float32) for k in ("Uz", "Ur", "Un")}
        return W.m3f(pa, pb, {}, "msb", np.random.default_rng(0))["func_rank"]
    finally: W.accs = o
# K72: нейрон 1 у A живой, у B под тем же номером — постоянный, а пара A1 — живой нейрон B2
def m8_live(W):
    r = np.random.default_rng(1); hA = r.normal(size=(200, 3)); n_ = lambda: .1 * r.normal(size=200)
    hB = np.stack([hA[:, 0] + n_(), np.full(200, .3), hA[:, 1] + n_(), hA[:, 2] + n_()], 1)  # B вырос: 4 нейрона, у B1 — постоянный
    o = W.m8(hA, hB, hB); return (o["next"]["n_live"], o["next"]["ident_live"])
# K75: постоянный нейрон только среди новых нейронов B (вне общего блока)
def m8_constB(W):
    r = np.random.default_rng(2); hA = r.normal(size=(200, 3)); hB = np.concatenate([hA + .1 * r.normal(size=(200, 3)), np.full((200, 1), .7)], 1)
    return W.m8(hA, hB, hB)["const_B"]
for mid, f in (("K59", m3f_seq), ("K72", m8_live), ("K75", m8_constB)):  # K72 — B больше A, постоянный в общем блоке B
    M = load(os.path.join(R, "_tmp", "mut", mid), "W_" + mid); a, b = f(O), f(M)
    out[mid] = {"orig": a, "mut": b, "changes": a != b}; print(mid, a, "→", b, "МЕНЯЕТ" if a != b else "не меняет")
RES = os.path.join(HERE, "probe_r1.json"); res = json.load(open(RES))
for k, v in out.items(): res.setdefault(k, {})["targeted"] = v; res[k]["changes"] = res[k].get("changes", False) or v["changes"]
json.dump(res, open(RES, "w"), ensure_ascii=False, indent=1, default=str)
