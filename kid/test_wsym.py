"""Самопроверка kid/wsym.py (ВЕСА-1) на заглушке: GRU IN 12, H 16; обучение — 40 шагов, только как проверка кода.
Запуск: OMP_NUM_THREADS=1 python3 kid/test_wsym.py   →   «ИТОГ: всё прошло» или список провалов."""
import copy, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2, gru, wsym

kid2.IN, kid2.H, kid2.C = 12, 16, 10
rng = np.random.default_rng(0); fails = []


def check(ok, what):
    print(("ок  " if ok else "ПРОВАЛ ") + what, flush=True)
    if not ok: fails.append(what)


def net(seed):
    n = gru.GRU(np.random.default_rng(seed))
    for k in ("bz", "br", "bn", "bo"): n.p[k] = np.random.default_rng(seed + 1).normal(0, .5, n.p[k].shape).astype(np.float32)
    return n


def P(n, X): return n.fwd(X)[1]


X = rng.normal(0, 1, (7, 64, 12)).astype(np.float32); Y = rng.integers(0, 10, 64)
a = net(1); perm = rng.permutation(16); sign = rng.choice([-1., 1.], 16); assert (sign < 0).any() and (perm != np.arange(16)).any()

# 1. функция не меняется
b = copy.deepcopy(a); wsym.transform_net(b, perm, sign); d1 = float(np.abs(P(b, X) - P(a, X)).max())
check(d1 < 1e-5, f"знаковая перестановка не меняет функцию: max|ΔP| = {d1:.2e}")

# 2. контроли: каждая неверная формула меняет функцию; тождество — ровно та же
def bad(k, mk):
    c = copy.deepcopy(b); Q = wsym.qmat(perm, sign); c.p[k] = mk(a.p[k], Q).astype(np.float32); return float(np.abs(P(c, X) - P(a, X)).max())
for k, mk, what in (("Un", lambda x, Q: Q.T @ x @ np.abs(Q), "Un без знака справа"), ("Wz", lambda x, Q: x @ Q, "знак у ворот z"),
                    ("Ur", lambda x, Q: Q.T @ x @ Q, "знак у ворот r"), ("Wo", lambda x, Q: x, "Wo не переставлен"),
                    ("bn", lambda x, Q: x @ np.abs(Q), "bn без знака"), ("Uz", lambda x, Q: np.abs(Q).T @ x @ np.abs(Q), "Uz без знака слева")):
    dd = bad(k, mk); check(dd > 1e-3, f"контроль «{what}» меняет функцию: max|ΔP| = {dd:.3f}")
c = copy.deepcopy(a); wsym.transform_net(c, np.arange(16), np.ones(16)); d0 = float(np.abs(P(c, X) - P(a, X)).max())
check(d0 == 0.0, f"тождество даёт ту же функцию бит в бит: {d0}")
e = copy.deepcopy(a); e.ema = {k: (x * 1.1).astype(np.float32) for k, x in a.p.items()}; ref = copy.deepcopy(a); ref.p = {k: x.copy() for k, x in e.ema.items()}
wsym.transform_net(e, perm, sign); sh = copy.deepcopy(a); sh.p = e.ema; de = float(np.abs(P(sh, X) - P(ref, X)).max())
check(de < 1e-5, f"тень весов: функция тени не меняется (max|ΔP| = {de:.2e})")
check(all(np.array_equal(e.ema[k], (np.float32(1.1) * e.p[k]).astype(np.float32)) for k in a.p), "тень переставлена вместе с весами: ema = 1,1·p и после перестановки")
# соглашение: новый нейрон j — старый perm[j] со знаком s[j] (входы Wn, выход Wo), ворота — без знака
ok = all(np.array_equal(b.p["Wn"][:, j], (sign[j] * a.p["Wn"][:, perm[j]]).astype(np.float32)) and np.array_equal(b.p["Wo"][j], (sign[j] * a.p["Wo"][perm[j]]).astype(np.float32))
         and np.array_equal(b.p["Wz"][:, j], a.p["Wz"][:, perm[j]]) for j in range(16))
check(ok, "соглашение: нейрон j новой сети = нейрон perm[j] старой со знаком s[j]")

# 3. обратное преобразование возвращает веса бит в бит (p и v)
ip, isg = wsym.inverse(perm, sign); back = wsym.transform(wsym.transform(a.p, perm, sign), ip, isg)
check(all(np.array_equal(back[k], a.p[k]) for k in a.p), "обратное преобразование: веса бит в бит")
v0 = {k: np.abs(x) for k, x in a.p.items()}; vb = wsym.transform(wsym.transform(v0, perm, sign, "v"), ip, isg, "v")
check(all(np.array_equal(vb[k], v0[k]) for k in v0), "обратное преобразование: v бит в бит")

# 4. обучение переходит в себя: Adam + EWC (λ 20) + обрезка градиента по общей норме, 40 шагов на одних примерах
A = net(3); A.fisher = {k: np.abs(np.random.default_rng(5).normal(0, 1, x.shape)).astype(np.float32) for k, x in A.p.items()}
A.anchor = {k: (x + np.random.default_rng(6).normal(0, .1, x.shape)).astype(np.float32) for k, x in A.p.items()}
B = wsym.transform_net(copy.deepcopy(A), perm, sign); clipped = 0
for t in range(40):
    r = np.random.default_rng(100 + t); Xt = r.normal(0, 1, (5, 32, 12)).astype(np.float32); Yt = r.integers(0, 10, 32)
    w = np.full(32, 30. if t % 2 else 1., np.float32)  # большой вес примеров — обрезка градиента срабатывает
    g, _ = A.grads(Xt, Yt, w); g0 = A.p  # grads уже обрезан; проверяем, что обрезка была: норма ровно 5
    clipped += abs(np.sqrt(sum((x.astype(np.float64) ** 2).sum() for x in g.values())) - 5) < 1e-3
    A.step(Xt, Yt, w, 1e-2, ewc=20.); B.step(Xt, Yt, w, 1e-2, ewc=20.)
check(clipped >= 10, f"обрезка градиента срабатывала: {clipped} шагов из 40")
TA = wsym.transform_net(copy.deepcopy(A), perm, sign)
for nm in ("p", "m", "v", "fisher", "anchor"):
    da = max(float(np.abs(getattr(TA, nm)[k].astype(np.float64) - getattr(B, nm)[k]).max() / (np.abs(getattr(B, nm)[k]).max() + 1e-12)) for k in A.p)
    check(da < 1e-3, f"после 40 шагов: {nm} переставленной сети = переставленный {nm} исходной (отн. откл. {da:.1e})")
dd = float(np.abs(A.p["Uz"] - TA.p["Uz"]).max()); check(dd > 1e-2, f"заглушка не вырождена: Uz до и после перестановки различны ({dd:.3f})")

# 5. сон (consolidate): Фишер и якорь тоже переходят в себя
mem = [(np.random.default_rng(200 + i).normal(0, 1, (5, 16, 12)).astype(np.float32), np.random.default_rng(300 + i).integers(0, 10, 16)) for i in range(50)]
A.consolidate(mem, np.random.default_rng(7)); B.consolidate(mem, np.random.default_rng(7)); TA = wsym.transform_net(copy.deepcopy(A), perm, sign)
for nm in ("fisher", "anchor"):
    da = max(float(np.abs(getattr(TA, nm)[k].astype(np.float64) - getattr(B, nm)[k]).max() / (np.abs(getattr(B, nm)[k]).max() + 1e-12)) for k in A.p)
    check(da < 1e-3, f"сон: {nm} переходит в себя (отн. откл. {da:.1e})")

# 7. калибровки (литература ВЕСА-1, С1): на входах малыша (kid2.batch: цифра a, цифра b, код урока — всегда горят) функция не меняется
F6 = 6; kid2.IN = 20 + F6; IN6 = kid2.IN; G = net(11); G.p["Wz"], G.p["Wr"], G.p["Wn"] = (np.random.default_rng(12 + i).normal(0, 1, (IN6, 16)).astype(np.float32) for i in range(3))
Xb = np.concatenate([kid2.batch(np.random.default_rng(20 + d), list(range(F6)) * 8, nd=d)[0] for d in (3,)], 1)
def gshift(p, rr, part=False, nobias=False, col=False):
    q = {k: x.astype(np.float64).copy() for k, x in p.items()}
    for g in ("z", "r", "n"):
        for lo, hi in wsym.blocks(IN6):
            u = rr.normal(0, 2, 16); q["W" + g][lo:(hi - 1 if part else hi)] += u
            if not nobias: q["b" + g] -= u
    if col: q["Wo"][:, 0] += rr.normal(0, 2, 16)
    else: q["Wo"] += rr.normal(0, 2, (16, 1)); q["bo"] += 3.
    return {k: q[k].astype(np.float32) for k in q}
def PG(p, X): c = copy.deepcopy(G); c.p = p; return c.fwd(X)[1]
P0g = PG(G.p, Xb); dg = float(np.abs(PG(gshift(G.p, np.random.default_rng(30)), Xb) - P0g).max())
check(dg < 1e-5, f"калибровка (сдвиг блока входа со смещением, сдвиг строк W_o и b_o) не меняет функцию: max|ΔP| = {dg:.2e}")
for kw, what in (({"part": True}, "сдвиг блока без одной строки"), ({"nobias": True}, "сдвиг блока без смещения"), ({"col": True}, "сдвиг одного столбца W_o")):
    dd = float(np.abs(PG(gshift(G.p, np.random.default_rng(31), **kw), Xb) - P0g).max()); check(dd > 1e-3, f"контроль «{what}» меняет функцию: {dd:.3f}")
gf = wsym.gauge_fix(G.p); dd = float(np.abs(PG(gf, Xb) - P0g).max()); check(dd < 1e-5, f"gauge_fix не меняет функцию: {dd:.2e}")
gf2 = wsym.gauge_fix(gshift(G.p, np.random.default_rng(32))); du = max(float(np.abs(gf2[k] - gf[k]).max()) for k in gf)
check(du < 1e-4, f"gauge_fix единственен на орбите калибровок: {du:.1e}")
dc = max(float(np.abs(wsym.gauge_fix(wsym.transform(G.p, perm, sign))[k] - wsym.transform(gf, perm, sign)[k]).max()) for k in gf)
check(dc < 1e-5, f"gauge_fix перестановочен со знаковыми перестановками: {dc:.1e}")
gp = wsym.gauge_part(G.p); check(max(float(np.abs(gp[k]).max()) for k in gp) > 1e-2, "калибровочная часть заглушки не нулевая")
check(max(float(np.abs(gp[k] + gf[k] - G.p[k]).max()) for k in gp) < 1e-6, "gauge_part + gauge_fix = веса")
# законы сохранения калибровок: SGD (с обрезкой) их держит, Adam ломает
def gauge_coords(p):
    out = [p["Wo"].astype(np.float64).sum(1), [p["bo"].astype(np.float64).sum()]]
    for g in ("z", "r", "n"):
        for lo, hi in wsym.blocks(IN6): out.append(p["W" + g][lo:hi].astype(np.float64).sum(0) - p["b" + g])
    return np.concatenate([np.ravel(x) for x in out])
Ysg = kid2.batch(np.random.default_rng(20), list(range(F6)) * 8, nd=3)[1]
S1 = copy.deepcopy(G); c0 = gauge_coords(S1.p)
for t in range(5):
    gg, _ = S1.grads(Xb, Ysg, np.full(len(Ysg), 30., np.float32)); S1.p = {k: (S1.p[k] - 1e-2 * gg[k]).astype(np.float32) for k in S1.p}
dsg = float(np.abs(gauge_coords(S1.p) - c0).max()); dmove = max(float(np.abs(S1.p[k] - G.p[k]).max()) for k in G.p)
check(dsg < 1e-4 and dmove > 1e-2, f"SGD с обрезкой держит {len(c0)} калибровочных сумм: сдвиг {dsg:.1e} при движении весов {dmove:.3f}")
A1 = copy.deepcopy(G)
for t in range(5): A1.step(Xb, Ysg, np.full(len(Ysg), 30., np.float32), 1e-2)
dad = float(np.abs(gauge_coords(A1.p) - c0).max()); check(dad > 1e-3, f"Adam ломает калибровочные суммы: сдвиг {dad:.3f}")
check(len(c0) == 10 * 16 + 1, f"калибровочных направлений 10H + 1 = {10 * 16 + 1}: {len(c0)}")

# 6. порядок группы
check(abs(wsym.group_log10(90) - 165.26) < 0.01 and abs(wsym.group_log10(240) - 540.9) < 0.1,
      f"log10 |группы|: H 90 — {wsym.group_log10(90):.2f}, H 240 — {wsym.group_log10(240):.2f}")

print("ИТОГ: всё прошло" if not fails else f"ИТОГ: провалов {len(fails)}: {fails}")
sys.exit(1 if fails else 0)
