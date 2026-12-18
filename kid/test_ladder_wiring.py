# Автор — Независимый проверяющий, LADDER-01 р2 (reviewer/rounds/2026-12-15_LADDER-01_2/test_ladder_wiring.py); перенесено в kid/ без изменений (его находка № 2, вердикт «верно»).
"""LADDER-01, раунд 2 проверяющего: проверки обвязки kid/ladder.py, которых нет в kid/test_ladder.py (патч к самопроверке).
python3 test_ladder_wiring.py <папка kid> — код выхода 1 при провале. Только заглушки и сутки по 2 пачки; < 30 с процессора.
Значения — литералами из PILOT_PLAN.md (6995dd50), а не из констант модуля: иначе мутанты констант живы (память проверяющего, § 1)."""
import math, os, sys, traceback, multiprocessing
os.environ["KID_TASKS"] = "matmul"
sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "kid"))
import numpy as np
import ladder as L

OK = True
def check(name, fn):
    global OK
    try: c, extra = fn()
    except Exception as e: c, extra = False, f"исключение {type(e).__name__}: {e}"
    OK &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))

LR = 1e-3; CHILD = list(range(16)); A1, A2, A3 = list(range(16, 24)), list(range(24, 29)), list(range(29, 35))
ORIG = {k: getattr(L, k) for k in ("period", "live_day", "ret", "diag", "curve_point", "probe", "entry", "run_ref", "run_chain", "run_noarea",
                                    "run_child", "run_learn", "lessons", "batch")}
STEP, CONS = L.Net.step, L.Net.consolidate
def restore():
    for k, v in ORIG.items(): setattr(L, k, v)
    L.Net.step, L.Net.consolidate = STEP, CONS; L.DAY = 640


def trained(seed=21, H=90, days=3):
    L.DAY = 640; net = L.Net(np.random.default_rng(seed), H); st = L.new_state()
    for d in range(days): L.live_day(net, st, seed, 0, "child", d, CHILD, [], 1.)
    return net, st


def kl_fwd(P0s, net, probe):  # своя формула: среднее по примерам Σ P0·log(P0/P1)
    v = []
    for (X, _), P0 in zip(probe, P0s):
        P1 = net.fwd(X)[1]; v.append((P0 * (np.log(P0 + 1e-12) - np.log(P1 + 1e-12))).sum(1))
    return float(np.concatenate(v).mean())


class _Res:
    def __init__(s, v): s.v = v
    def get(s): return s.v
class FakePool:  # синхронный пул: part_life / part_cause без процессов
    def __init__(s, *a, **k): pass
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def apply_async(s, f, args): return _Res(f(*args))


# ---------------------------------------------------------------- W1. run_ref: зёрна, размер, замедление, маска
def w1():
    rec = {}
    def per(net, st, seed, aid, arm, ndays, new, old, s, brakes=True, slow=1, every=4):
        rec[arm] = dict(fp=L.fp(net), H=net.H, aid=aid, new=list(new), old=list(old), s=s, slow=slow, brakes=brakes,
                        mask=None if net.mask is None else {k: v.copy() for k, v in net.mask.items()}); return []
    L.period, L.ret = per, (lambda n: {})
    seed = 7
    for kind, a, H in (("R90", 2, 90), ("R90alt", 2, 90), ("Rsize", 2, 150), ("R90slow2", 2, 90), ("R90slow4", 2, 90), ("R90dmg", 1, 90)):
        L.run_ref(seed, 10, a, H, kind); rec[kind]["area"] = a
    restore()
    exp_fp = lambda st_, H: L.fp(L.Net(np.random.default_rng(st_), H))
    c = [rec["R90"]["fp"] == exp_fp([seed, 4, 1, 2, 90], 90), rec["R90alt"]["fp"] == exp_fp([seed, 4, 2, 2, 90], 90), rec["R90alt"]["fp"] != rec["R90"]["fp"],
         rec["Rsize"]["H"] == 150 and rec["Rsize"]["fp"] == exp_fp([seed, 4, 1, 2, 150], 150),
         rec["R90slow2"]["slow"] == 2 and rec["R90slow4"]["slow"] == 4 and rec["R90"]["slow"] == 1,
         all(rec[k]["new"] == A2 and rec[k]["old"] == CHILD + A1 and rec[k]["s"] == .5 and rec[k]["aid"] == 2 for k in ("R90", "R90alt", "Rsize", "R90slow2", "R90slow4"))]
    m = rec["R90dmg"]["mask"]; rm = np.random.default_rng([seed, 8]); em = {k: (rm.random(v.shape) < .5).astype(np.float32) for k, v in L.init_p(np.random.default_rng(0), 90).items()}
    fr = float(np.mean(np.concatenate([v.ravel() for v in m.values()])))
    c.append(all(np.array_equal(m[k], em[k]) for k in em) and abs(fr - .5) < .02)
    return all(c), str([int(x) for x in c]) + f" доля обучаемых R90dmg {fr:.3f}"


# ---------------------------------------------------------------- W2. part_life: какие ссылки, какой снимок
def w2():
    calls = {"ref": [], "chain": [], "noarea": [], "child": []}
    snaps = {Lx: (L.Net(np.random.default_rng(i), 90), L.new_state()) for i, Lx in enumerate(("L1", "L2", "L3"))}
    def child(seed, sc, brakes=True): calls["child"].append(brakes); return {"arm": "child", "snaps": snaps, "curve": [], "info": {}, "sec": 0}
    def ref(seed, sc, area, H, kind="R90"): calls["ref"].append((area, kind, H)); return {"arm": kind, "area": area}
    def chain(seed, sc, arm, snap): calls["chain"].append((arm, snap is snaps["L3"])); return {"arm": arm}
    def noarea(seed, sc, arm, snap): calls["noarea"].append((arm, snap is snaps["L3"])); return {"arm": arm}
    L.run_child, L.run_ref, L.run_chain, L.run_noarea = child, ref, chain, noarea
    mp = multiprocessing.Pool; multiprocessing.Pool = FakePool
    try: L.part_life(5, 10, 4)
    finally: multiprocessing.Pool = mp; restore()
    want_ref = {(a, k, H) for a in (1, 2, 3) for k, H in (("R90", 90), ("R90alt", 90), ("Rsize", 90 + 30 * a), ("R90slow2", 90), ("R90slow4", 90))} | {(1, "R90dmg", 90)}
    c = [set(calls["ref"]) == want_ref and len(calls["ref"]) == 16, calls["child"] == [True],
         sorted(calls["chain"]) == sorted((a, True) for a in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg")),
         sorted(calls["noarea"]) == [("base_noarea", True), ("g_sp_noarea", True)]]
    return all(c), str([int(x) for x in c])


# ---------------------------------------------------------------- W3. part_cause: снимок и тормоза каждой ветви
def w3():
    calls = []; kids = {}
    def child(seed, sc, brakes=True):
        sn = {Lx: (L.Net(np.random.default_rng(10 * brakes + i), 90), L.new_state()) for i, Lx in enumerate(("L1", "L2", "L3"))} if brakes else \
             {"L3": (L.Net(np.random.default_rng(99), 90), L.new_state())}
        kids[brakes] = sn; return {"arm": "child" if brakes else "child_nb", "snaps": sn, "curve": [], "info": {}, "sec": 0}
    def learn(seed, sc, arm, snap, brakes=True): calls.append((arm, snap, brakes)); return {"arm": arm}
    L.run_child, L.run_learn, L.probe = child, learn, (lambda net, seed, steps: [0.])
    mp = multiprocessing.Pool; multiprocessing.Pool = FakePool
    try: L.part_cause(5, 10, 4)
    finally: multiprocessing.Pool = mp; restore()
    got = {a: (s, b) for a, s, b in calls}; K, N = kids[True], kids[False]
    want = {"LR90": (None, True), "LR90nb": (None, False), "LR90alt": (None, True), "L_base_L1": (K["L1"], True), "L_base_L2": (K["L2"], True), "L_base_L3": (K["L3"], True),
            "L_int1": (K["L3"], False), "L_int2": (N["L3"], False), "L_int3": (K["L3"], True), "L_int3_dmg": (K["L3"], True), "L_int3_up": (K["L3"], True),
            "L_int4": (K["L3"], True), "L_int4_rand": (K["L3"], True), "L_int5": (K["L3"], True)}
    bad = [a for a in want if a not in got or got[a][0] is not want[a][0] or got[a][1] != want[a][1]]
    return not bad and len(calls) == 14, f"расхождения: {bad}"  # 14 с LR90alt (автор, по р3 № 2 проверяющего)


# ---------------------------------------------------------------- W4. run_child: сутки снимков, тормоза, поток детства
def w4():
    rec = []
    def lv(net, st, seed, aid, arm, day, new, old, s, brakes=True, slow=1):
        net.t += 1; rec.append((arm, aid, tuple(new), tuple(old), s, brakes))
    L.live_day, L.curve_point, L.ret, L.diag = lv, (lambda n, c: []), (lambda n: {}), (lambda n, p: {})
    try:
        a = L.run_child(3, 160, True); na = len(rec); b = L.run_child(3, 160, False)
    finally: restore()
    c = [a["snaps"]["L1"][0].t == 1 and a["snaps"]["L2"][0].t == 3 and a["snaps"]["L3"][0].t == 9, set(b["snaps"]) == {"L3"} and b["snaps"]["L3"][0].t == 9,
         all(r == ("child", 0, tuple(CHILD), (), 1., True) for r in rec[:na]), all(r == ("child_nb", 0, tuple(CHILD), (), 1., False) for r in rec[na:])]
    return all(c), str([int(x) for x in c])


# ---------------------------------------------------------------- W5. copy_net: всё состояние
def w5():
    net, _ = trained(5); q = L.copy_net(net)
    same = lambda a, b: all(np.array_equal(a[k], b[k]) and a[k] is not b[k] for k in a)
    c = [same(net.p, q.p), same(net.m, q.m), same(net.v, q.v), net.t == q.t and net.t > 0, same(net.fisher, q.fisher), same(net.anchor, q.anchor)]
    return all(c), str([int(x) for x in c])


# ---------------------------------------------------------------- W6. вход в область: рост, копии, сжатие, равная порча
def newmask(Ho, Hn, shapes):  # своя карта записей новых нейронов
    m = {}
    for k, sh in shapes.items():
        a = np.zeros(sh, bool)
        if k in ("Wz", "Wr", "Wn"): a[:, Ho:] = True
        elif k in ("Uz", "Ur", "Un"): a[:, Ho:] = True; a[Ho:, :] = True
        elif k in ("bz", "br", "bn"): a[Ho:] = True
        elif k == "Wo": a[Ho:, :] = True
        m[k] = a
    return m


def w6():
    base, st = trained(6); seed, area, seen = 13, 2, CHILD + A1; res = {}
    for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
        net = L.copy_net(base); ev = L.entry(arm, net, L.copy_state(st), seed, area, seen); res[arm] = (net, ev)
    c = {}
    n, ev = res["base"]; c["base"] = L.fp(n) == L.fp(base) and n.t == base.t
    n, ev = res["a_grow"]; c["a_grow"] = n.H == 120 and n.mask is None and n.t == 0
    n, ev = res["a_freeze"]; nm = newmask(90, 120, {k: v.shape for k, v in n.p.items()})
    tr = {k: nm[k].copy() for k in nm}
    for k in ("Uz", "Ur", "Un"): tr[k][90:, :90] = False  # связи новые → старые заморожены в 0
    c["a_freeze"] = n.H == 120 and n.t == 0 and n.mask is not None and all(np.array_equal(n.mask[k] > 0, tr[k]) for k in tr)
    n, ev = res["a_dup"]; nm = newmask(90, 120, {k: v.shape for k, v in n.p.items()}); idx = np.array(ev["idx"])
    c["a_dup"] = (n.H == 120 and n.t == 0 and len(idx) == 30 and not np.array_equal(idx, np.arange(30))
                  and all(not n.fisher[k][nm[k]].any() for k in nm) and all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p) and ev["maxdP"] < 1e-5)
    n, ev = res["g_sp"]; q = L.init_p(np.random.default_rng([seed, 6, 1, area]), 90)
    c["g_sp"] = all(np.allclose(n.p[k], .6 * base.p[k] + .01 * q[k], atol=1e-7) for k in n.p) and n.t == 0 and all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p)
    n, ev = res["g_dmg"]; pr = L.probe_set(seen); P0 = [base.fwd(X)[1] for X, _ in pr]
    tri = L.copy_net(base); L.shrink_perturb(tri, np.random.default_rng([seed, 6, 1, area])); tgt = kl_fwd(P0, tri, pr); got = kl_fwd(P0, n, pr)
    rel = [np.linalg.norm(n.p[k] - base.p[k]) / np.linalg.norm(base.p[k]) for k in n.p if np.linalg.norm(base.p[k]) > 0]
    c["g_dmg"] = (abs(ev["target"] - tgt) <= 1e-5 * tgt and abs(got - tgt) <= .02 * tgt and n.t == 0
                  and all(abs(np.linalg.norm(n.p[k]) - np.linalg.norm(base.p[k])) <= 1e-4 * max(np.linalg.norm(base.p[k]), 1e-6) for k in n.p)
                  and max(rel) / min(rel) < 2.5 and all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p))
    extra = f"цель {tgt:.4f}, вышло {got:.4f}, ev {ev['target']:.4f}, отн. сдвиг тензоров {min(rel):.3f}…{max(rel):.3f}"
    # большая цель: σ > 1 должна находиться (сжатие λ 0,1)
    tri = L.copy_net(base); L.shrink_perturb(tri, np.random.default_rng(5), lam=.1); big = kl_fwd(P0, tri, pr)
    m2 = L.copy_net(base); sg, _ = L.match_damage(m2, big, pr, np.random.default_rng(6)); g2 = kl_fwd(P0, m2, pr)
    c["big"] = abs(g2 - big) <= .02 * big
    extra += f"; большая цель {big:.3f}: σ {sg:.2f}, вышло {g2:.3f}"
    # масштаб входов новых нейронов (план: N(0, 49^−½) и N(0, H_new^−½)); a_grow — свежие столбцы 90..119
    n, ev = res["a_grow"]; sw = float(np.std(np.concatenate([n.p[k][:, 90:].ravel() for k in ("Wz", "Wr", "Wn")])))
    su = float(np.std(np.concatenate([n.p[k][:, 90:].ravel() for k in ("Uz", "Ur", "Un")])))
    c["scale"] = abs(sw / 49 ** -.5 - 1) < .05 and abs(su / 120 ** -.5 - 1) < .05
    extra += f"; ст. откл. входов новых {sw:.4f} (ждём {49 ** -.5:.4f}), рекуррентных {su:.4f} (ждём {120 ** -.5:.4f})"
    # шум равной порчи — по формуле док-строки norm_noise: (p + σ·rms(p)·ε)·‖p‖/‖p + σ·rms(p)·ε‖ (в плане — без rms: расхождение, находка)
    eps = {k: np.random.default_rng([3, i]).normal(0, 1, v.shape).astype(np.float32) for i, (k, v) in enumerate(base.p.items())}; sg_ = .7
    mine = {}
    for k, v in base.p.items():
        nv = np.linalg.norm(v); w = v + sg_ * (nv / math.sqrt(v.size)) * eps[k] if nv > 0 else v; mine[k] = w * (nv / np.linalg.norm(w)) if nv > 0 else v
    got_nn = L.norm_noise(base.p, eps, sg_)
    c["norm_noise"] = all(np.allclose(got_nn[k], mine[k], rtol=1e-5, atol=1e-7) for k in mine)
    return all(c.values()), f"{ {k: int(v) for k, v in c.items()} }; {extra}"


# ---------------------------------------------------------------- W7. вмешательства В3
def satur(net, probe):  # своя насыщенность по плану: доля (пример, шаг) с z > 0,99, z < 0,01 или |n| > 0,99
    cnt = np.zeros(net.H); tot = 0
    for X, _ in probe:
        (cache, _), _ = net.fwd(X)
        for (_, h, z, r, n) in cache: cnt += ((z > .99) | (z < .01) | (np.abs(n) > .99)).sum(0); tot += len(h)
    return cnt / tot


def w7():
    base, _ = trained(7); seed = 17
    rb = np.random.default_rng(1); j = rb.choice(90, 40, replace=False); base.p["bz"][j] = np.linspace(2, 8, 40).astype(np.float32)  # насыщение разной силы
    pr = L.probe_set(CHILD); P0 = [base.fwd(X)[1] for X, _ in pr]; q = L.init_p(np.random.default_rng([seed, 6, 3, 1]), 90); out = {}
    for arm in ("L_int3", "L_int3_up", "L_int3_dmg", "L_int4", "L_int4_rand", "L_int5", "L_base_L3"):
        n = L.copy_net(base); out[arm] = (n, L.learn_entry(arm, n, seed))
    c = {}
    n, ev = out["L_int3"]
    c["int3"] = all(abs(ev["factor"][k] - np.linalg.norm(q[k]) / np.linalg.norm(base.p[k])) < 1e-6 * ev["factor"][k] for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un", "Wo")) \
        and all(np.array_equal(n.p[k], base.p[k]) for k in ("bz", "br", "bn", "bo")) and n.t == base.t
    n, ev = out["L_int3_up"]
    c["int3_up"] = all(abs(ev["factor"][k] - np.linalg.norm(base.p[k]) / np.linalg.norm(q[k])) < 1e-6 * ev["factor"][k] for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un", "Wo"))
    n, ev = out["L_int3_dmg"]; tri = L.copy_net(base)
    for k in ("Wz", "Wr", "Wn", "Uz", "Ur", "Un", "Wo"): tri.p[k] = (base.p[k] * (np.linalg.norm(q[k]) / np.linalg.norm(base.p[k]))).astype(np.float32)
    tgt = kl_fwd(P0, tri, pr); c["int3_dmg"] = abs(ev["target"] - tgt) <= 1e-4 * tgt and abs(kl_fwd(P0, n, pr) - tgt) <= .02 * tgt
    s = satur(base, pr); want = np.sort(np.argsort(-s, kind="stable")[:22])  # 25 % от 90 = 22,5 → 22 (round к чётному)
    n, ev = out["L_int4"]; c["int4"] = np.array_equal(np.array(ev["idx"]), want) and s[want].min() >= np.sort(s)[::-1][21] - 1e-12
    n, ev = out["L_int4_rand"]; c["int4_rand"] = np.array_equal(np.array(ev["idx"]), np.sort(np.random.default_rng([seed, 6, 44, 1]).choice(90, 22, replace=False)))
    n, ev = out["L_int5"]; c["int5"] = n.t == 0 and all(not n.m[k].any() and not n.v[k].any() for k in n.p)
    n, ev = out["L_base_L3"]; c["base"] = L.fp(n) == L.fp(base) and n.t == base.t
    return all(c.values()), str({k: int(v) for k, v in c.items()})


# ---------------------------------------------------------------- W8. run_learn: память пуста, поток, доля, тормоза
def w8():
    net, st = trained(8); rec = {}
    def per(net_, st_, seed, aid, arm, ndays, new, old, s, brakes=True, slow=1, every=4):
        rec[arm] = (len(st_["mem"]), aid, list(new), list(old), s, brakes, ndays); return []
    L.period, L.probe, L.ret, L.diag = per, (lambda n, s, k: []), (lambda n: {}), (lambda n, p: {})
    try:
        L.run_learn(4, 10, "L_base_L3", (net, st), True); L.run_learn(4, 10, "L_int1", (net, st), False); L.run_learn(4, 10, "LR90", None, True)
    finally: restore()
    c = [len(st["mem"]) > 0, rec["L_base_L3"] == (0, 11, A1, [], 1., True, 48), rec["L_int1"] == (0, 11, A1, [], 1., False, 48), rec["LR90"] == (0, 11, A1, [], 1., True, 48)]
    return all(c), str(rec)


# ---------------------------------------------------------------- W9. зонд: шаг постоянный 10⁻³, без EWC, Adam как есть
def w9():
    net, _ = trained(9); t0 = net.t; rec = []
    def spy(s, X, Y, w, lr, ewc=0.): rec.append((s.t, lr, ewc)); return STEP(s, X, Y, w, lr, ewc)
    L.Net.step = spy
    try: cur = L.probe(net, 9, 40)
    finally: restore()
    c = [len(rec) == 40, all(r[1] == LR for r in rec), all(r[2] == 0 for r in rec), rec[0][0] == t0, len(cur) == 21, net.t == t0]
    return all(c), str([int(x) for x in c])


# ---------------------------------------------------------------- W10. сутки: шаг днём и ночью, консолидация, сон, память, замедление
def w10():
    c = {}; L.DAY = 64; rec = []
    def spy(s, X, Y, w, lr, ewc=0.): rec.append((lr, ewc)); return STEP(s, X, Y, w, lr, ewc)
    cons = [0]
    def scons(s, mem, r, make=None): cons[0] += 1; return CONS(s, mem, r, make)
    bat = []
    def sb(rng, codes, nd=None): bat.append(nd); return ORIG["batch"](rng, codes, nd)
    L.Net.step, L.Net.consolidate, L.batch = spy, scons, sb
    try:
        net = L.Net(np.random.default_rng(1), 90); st = L.new_state()
        for d in range(2): L.live_day(net, st, 1, 1, "R90", d, A1, CHILD, .5)
        lr_b = [r[0] for r in rec]; nd_b = list(bat); ncons = cons[0]; rec.clear(); bat.clear()
        net = L.Net(np.random.default_rng(1), 90); st = L.new_state(); L.live_day(net, st, 1, 1, "LR90nb", 0, A1, [], 1., brakes=False)
        lr_nb = [r for r in rec]; rec.clear()
        net = L.Net(np.random.default_rng(1), 90)
        st = {"mem": [([0] * 32, 1)] * 700, "prio": list(np.linspace(.01, 1, 700)), "cnt": 0}; L.live_day(net, st, 1, 1, "R90", 0, A1, CHILD, .5)
        mem_len, mem_mean = len(st["mem"]), float(np.mean(st["prio"]))
        les = []
        def sl(r, new, old, s): les.append(1); return ORIG["lessons"](r, new, old, s)
        L.lessons = sl; net = L.Net(np.random.default_rng(1), 90); L.live_day(net, L.new_state(), 1, 1, "R90slow2", 0, A1, CHILD, .5, slow=2)
    finally: restore()
    c["lr_brakes"] = lr_b == [LR, LR * .75, LR * .5, LR * .5] * 2
    c["lr_nobrakes"] = all(r == (LR, 0.) for r in lr_nb) and len(lr_nb) == 4
    c["consolidations"] = ncons == 2
    c["sleep_len"] = sum(x is not None for x in nd_b) == 2 * 3  # в сутки: 2 сна + 1 пачка важности, длина из памяти
    c["memory"] = mem_len == 625 and mem_mean > float(np.mean(np.r_[np.linspace(.01, 1, 700)]))
    c["slow_lessons"] = len(les) == 2
    return all(c.values()), str({k: int(v) for k, v in c.items()}) + f" шаги {lr_b[:4]}"


# ---------------------------------------------------------------- W11. наборы замеров, точность, точки кривой
def w11():
    c = {}; sets = L._evalset("curve", [16, 17])
    c["curve_set"] = len(sets) == 7 and all(len(Y) == 100 for _, Y, _ in sets) and \
        all(np.array_equal(sets[T - 1][0][:, :50], L.batch(np.random.default_rng([7001, 16, T]), [16] * 50, nd=T)[0]) for T in range(1, 8))
    net, st = trained(11); ev = L.evaluate(net, [16, 17], "curve"); acc = {}
    for X, Y, cs in sets:
        P = net.fwd(X)[1]
        for cc in (16, 17): m = cs == cc; acc.setdefault(cc, []).append(((P.argmax(1) == Y)[m]).astype(float))
    my = {cc: float(np.concatenate(v).mean()) for cc, v in acc.items()}
    c["evaluate"] = all(abs(ev[str(cc)][0] - my[cc]) < 1e-6 for cc in (16, 17))
    c["curve_point"] = L.curve_point(net, [16, 17]) == [ev["16"][0], ev["17"][0]]
    days = [0]; pts = []
    def lv(net_, st_, seed, aid, arm, day, new, old, s, brakes=True, slow=1): days[0] += 1
    L.live_day, L.curve_point = lv, (lambda n, codes: pts.append(days[0]) or [0.])
    try: cur = L.period(net, st, 1, 1, "R90", 4, [16], [0], .5, every=2)
    finally: restore()
    c["period"] = pts == [0, 2, 4] and len(cur) == 3
    return all(c.values()), str({k: int(v) for k, v in c.items()}) + f" точки после суток {pts}"


# ---------------------------------------------------------------- W12. цепочка: прежние задачи копятся, доля ½; W13. без области
def w12():
    rec = []
    L.entry = lambda arm, net, st, seed, area, seen: rec.append(("entry", area, list(seen))) or {}
    def per(net, st, seed, aid, arm, ndays, new, old, s, brakes=True, slow=1, every=4): rec.append(("period", aid, list(new), list(old), s, ndays)); return []
    L.period, L.ret, L.diag = per, (lambda n: {}), (lambda n, p: {})
    net, st = trained(12)
    try: L.run_chain(2, 10, "base", (net, st))
    finally: restore()
    want = [("entry", 1, CHILD), ("period", 1, A1, CHILD, .5, 48), ("entry", 2, CHILD + A1), ("period", 2, A2, CHILD + A1, .5, 48),
            ("entry", 3, CHILD + A1 + A2), ("period", 3, A3, CHILD + A1 + A2, .5, 48)]
    return rec == want, str(rec[:2])


def w13():
    net, st = trained(13); seen = {}
    def per(net_, st_, seed, aid, arm, ndays, new, old, s, brakes=True, slow=1, every=4): seen[arm] = (L.fp(net_), aid, list(new), list(old), s); return []
    L.period, L.ret = per, (lambda n: {})
    try: a = L.run_noarea(2, 10, "base_noarea", (net, st)); b = L.run_noarea(2, 10, "g_sp_noarea", (net, st))
    finally: restore()
    c = [a["event"] == {} and seen["base_noarea"][0] == L.fp(net), seen["g_sp_noarea"][0] != L.fp(net), seen["base_noarea"][1:] == (9, [], CHILD, 0.)]
    return all(c), str([int(x) for x in c])


for name, fn in (("W1. run_ref: зёрна ссылок, размер, замедление, маска R90dmg", w1), ("W2. part_life: 16 ссылок, размер Rsize 90 + 30·a, цепочки от L3", w2),
                 ("W3. part_cause: снимок и тормоза каждой из 14 ветвей", w3), ("W4. run_child: снимки L1/L2/L3 в свои сутки, тормоза детства", w4),
                 ("W5. copy_net копирует всё состояние", w5), ("W6. вход в область: рост, копии, сжатие, равная порча (своя KL)", w6),
                 ("W7. вмешательства В3 по плану (своя насыщенность)", w7), ("W8. run_learn: память пуста, поток 11, s = 1, тормоза", w8),
                 ("W9. зонд: шаг 10⁻³, без EWC, Adam как есть", w9), ("W10. сутки: шаг днём и ночью, консолидация, сон, память, замедление", w10),
                 ("W11. наборы замеров, точность, точки кривой", w11), ("W12. цепочка: прежние задачи копятся, доля ½", w12), ("W13. период без области", w13)):
    check(name, fn)
print("ИТОГ:", "всё прошло" if OK else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if OK else 1)
