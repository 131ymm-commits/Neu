"""Проверки kid/levels.py на заглушках. python3 kid/test_levels.py
1. Шаг назад step_back даёт те же градиенты, что Kid.backward (kid/social.py), на одной траектории.
2. Многоклеточность: градиент организма (обе клетки и сигнал между ними) против конечных разностей — свои веса и общий геном.
3. Сигнал: клетка слышит сигнал партнёра шага t − 1 (на шаге 0 — нули); при нулевом выходе сигнала состояние A не зависит от b.
4. Рой: биты соседей по кольцу с задержкой на шаг; голосование большинством; чётные видят a, нечётные — b. 4б. Потеря одного члена на проверке.
5. Бюджет: H — наименьший, при котором параметров не меньше бюджета.
6. talk, cut и solo при бюджете M — те же, что talk10, cut10 и solo первой волны (kid/social.py): 40 шагов бит в бит; потеря члена у talk при M —
   in_cut первой волны бит в бит.
7. Контроли (по проверке кода до запуска): cellscut — сигнал остаётся нулём после обучения, веса GRU те же, что у cellsd; swarm10 — символы
   из 10 с задержкой на шаг, «тишина» — 10; общий ответ пары — argmax суммы log P; рой без связи — все слышат «тишину»."""
import os, sys, tempfile
import numpy as np
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import social as so, levels as L

ok = True
def check(good, msg):
    global ok; ok &= bool(good); print(("OK  " if good else "ПРОВАЛ ") + msg)

# 1. step_back = Kid.backward
r = np.random.default_rng(0); k = so.Kid(r, 9, 6, 0); k.p = {q: v.astype(np.float64) for q, v in k.p.items()}
X = [r.normal(0, 1, (5, 9)) for _ in range(4)]; hs = [np.zeros((5, 6))]; cs = []
for x in X: h, c = k.cell(x, hs[-1]); hs.append(h); cs.append(c)
dA = r.normal(0, .01, (5, 10)); g1 = k.backward(cs, hs, dA, [None] * 4)
g2 = {q: np.zeros_like(v) for q, v in k.p.items()}; g2["Wo"] = hs[-1].T @ dA; g2["bo"] = dA.sum(0); dh = dA @ k.p["Wo"].T
for t in range(3, -1, -1): _, dh = L.step_back(k.p, cs[t], dh, g2)
check(max(float(np.abs(g1[q] - g2[q]).max()) for q in g1) < 1e-12, "step_back: градиенты как у Kid.backward")

# 2. конечные разности организма
def fd_check(shared):
    r = np.random.default_rng(3); H = 5
    cA = L.Cell(r, H); cB = cA if shared else L.Cell(r, H)
    for c in {id(cA): cA, id(cB): cB}.values(): c.p = {q: v.astype(np.float64) for q, v in c.p.items()}
    a = r.integers(0, 10, (3, 4)); b = r.integers(0, 10, (3, 4)); ti = r.integers(0, so.NT, 4); G = r.normal(0, 1, (4, 10))
    def loss():  # L = Σ G·логиты организма
        st, _ = L.cells_forward(cA, cB, a, b, ti); return float((G * sum(st[w]["hs"][-1] @ c.p["Wo"] + c.p["bo"] for w, c in (("A", cA), ("B", cB))) / 2).sum())
    st, _ = L.cells_forward(cA, cB, a, b, ti); g = L.cells_backward(cA, cB, st, G)
    gt = {"A": {q: g["A"][q] + g["B"][q] for q in g["A"]}} if shared else g; worst = 0.
    for w, c in (("A", cA),) if shared else (("A", cA), ("B", cB)):
        for q in c.p:
            for idx in [tuple(r.integers(0, s_) for s_ in c.p[q].shape) for _ in range(4)]:
                old = c.p[q][idx]; c.p[q][idx] = old + 1e-6; lp = loss(); c.p[q][idx] = old - 1e-6; lm = loss(); c.p[q][idx] = old
                num = (lp - lm) / 2e-6; worst = max(worst, abs(num - gt[w][q][idx]) / (abs(num) + 1e-7))
    return worst
for shared in (False, True):
    w_ = fd_check(shared); check(w_ < 1e-4, f"многоклеточность ({'общий геном' if shared else 'свои веса'}): градиент против конечных разностей, отн. {w_:.1e}")

# 3. сигнал между клетками
r = np.random.default_rng(5); cA, cB = L.Cell(r, 6), L.Cell(r, 6); a = r.integers(0, 10, (4, 8)); b = r.integers(0, 10, (4, 8)); ti = r.integers(0, so.NT, 8)
st, _ = L.cells_forward(cA, cB, a, b, ti); sl = slice(so.D + so.NT, so.D + so.NT + L.M_SIG)
check(not st["B"]["c"][0][0][:, sl].any() and all(np.allclose(st["B"]["c"][t][0][:, sl], st["A"]["sg"][t - 1]) for t in range(1, 5))
      and all(np.allclose(st["A"]["c"][t][0][:, sl], st["B"]["sg"][t - 1]) for t in range(1, 5)), "сигнал: на шаге t слышен сигнал партнёра шага t − 1, на шаге 0 — нули")
for c in (cA, cB): c.p["Wc"][:] = 0; c.p["bc"][:] = 0
b2 = (b + 1) % 10; s1, _ = L.cells_forward(cA, cB, a, b, ti); s2, _ = L.cells_forward(cA, cB, a, b2, ti)
check(np.array_equal(s1["A"]["hs"][-1], s2["A"]["hs"][-1]) and not np.array_equal(s1["B"]["hs"][-1], s2["B"]["hs"][-1]), "без сигнала состояние A не зависит от b (утечки мимо канала нет)")

# 4. рой
r = np.random.default_rng(6); ants = [so.Kid(np.random.default_rng(20 + i), L.pin_swarm(), 5, 2) for i in range(L.N_SWARM)]
a = r.integers(0, 10, (3, 6)); b = r.integers(0, 10, (3, 6)); ti = r.integers(0, so.NT, 6); st, P = L.swarm_forward(ants, a, b, ti, np.random.default_rng(7))
heard = lambda i, t, side: st[i]["c"][t][0][:, so.D + so.NT + 3 * side: so.D + so.NT + 3 * side + 3].argmax(1)
N = L.N_SWARM; good = all((heard(i, 0, s_) == 2).all() for i in range(N) for s_ in (0, 1))
good &= all((heard(i, t, 0) == st[(i - 1) % N]["s"][t - 1]).all() and (heard(i, t, 1) == st[(i + 1) % N]["s"][t - 1]).all() for i in range(N) for t in range(1, 4))
good &= all((st[i]["c"][t][0][:, :so.D].argmax(1) == (a if i % 2 == 0 else b)[t]).all() for i in range(N) for t in range(3))
check(good, "рой: биты левого и правого соседа шага t − 1 (на шаге 0 — «тишина»); чётные видят a, нечётные — b")
Pv = [np.eye(10)[[1, 2]] for _ in range(5)] + [np.eye(10)[[3, 3]] for _ in range(3)]
check(list(L.vote(Pv)) == [1, 2], "голосование большинством")

# 4б. потеря одного члена (только проверка)
r = np.random.default_rng(8); cA, cB = L.Cell(r, 6), L.Cell(r, 6); a = r.integers(0, 10, (4, 8)); b = r.integers(0, 10, (4, 8)); ti = r.integers(0, so.NT, 8)
st, P = L.cells_forward(cA, cB, a, b, ti, dead="B"); sl = slice(so.D + so.NT, so.D + so.NT + L.M_SIG)
good = all(not st["A"]["c"][t][0][:, sl].any() for t in range(5)) and np.array_equal(P.argmax(1), (st["A"]["hs"][-1] @ cA.p["Wo"] + cA.p["bo"]).argmax(1))
st2, _ = L.cells_forward(cA, cB, a, b, ti); good &= any(st2["A"]["c"][t][0][:, sl].any() for t in range(1, 5))
check(good, "погибшая клетка: живая слышит нули, ответ организма — по живой клетке")
r = np.random.default_rng(9); a = r.integers(0, 10, (3, 6)); b = r.integers(0, 10, (3, 6)); ti = r.integers(0, so.NT, 6)
st, P = L.swarm_forward(ants, a, b, ti, np.random.default_rng(7), greedy=True, dead=3)
good = all((heard(2, t, 1) == 2).all() and (heard(4, t, 0) == 2).all() for t in range(4))
good &= all((heard(5, t, 0) == st[4]["s"][t - 1]).all() for t in range(1, 4))
check(good, "погибший муравей: соседи слышат от него «тишину», остальные связи целы")
T1 = [([(a, b, ti, (a[-1] + b[-1]) % 10)], (a, b, ti, (a[-1] + b[-1]) % 10))]
want = {"cells": {"in_loss", "in_mute"}, "cellscut": {"in_loss", "in_mute"}, "swarm": {"in_ant", "in_loss", "in_mute", "in_ant_mute"},
        "swarm10": {"in_ant", "in_loss", "in_mute", "in_ant_mute"}, "talk": {"in_joint", "in_loss"}, "cut": {"in_joint", "in_loss"}, "solo": set()}
want0 = {"swarm": {"in_ant"}, "swarm10": {"in_ant"}, "talk": {"in_joint"}, "cut": {"in_joint"}}
for arm_, H_ in (("cells", 6), ("cellscut", 6), ("swarm", 5), ("swarm10", 5), ("talk", 7), ("cut", 7), ("solo", 9)):
    ev = L.evaluate(arm_, L.make(arm_, H_, 0), T1, final=True); ev0 = L.evaluate(arm_, L.make(arm_, H_, 0), T1)
    good = {k for k in ev if k.startswith("in_")} == want[arm_] and {k for k in ev0 if k.startswith("in_")} == want0.get(arm_, set()) and ev["in"] == ev0["in"]
    good &= all(k.replace("in", "ood", 1) in ev for k in want[arm_])
    check(good, f"evaluate {arm_}: меры последней точки — {sorted(want[arm_]) or 'нет'}; обычная мера от них не меняется")
nets = L.make("cellscut", 6, 0); ev = L.evaluate("cellscut", nets, T1, final=True)
check(ev["in"] == ev["in_mute"], "cellscut: заглушённый канал на проверке ничего не меняет (сигнал и так нуль)")
nets = L.make("talk", 7, 1); o = so.pair_episode(nets["A"], nets["B"], a, b, ti, "talk", np.random.default_rng(7), greedy=True)
j = (np.log(o["A"]["P"] + 1e-12) + np.log(o["B"]["P"] + 1e-12)).argmax(1); y = (a[-1] + b[-1]) % 10
check(abs(L.evaluate("talk", nets, T1)["in_joint"][0] - (j == y).mean()) < 1e-12, "общий ответ пары: argmax суммы log P двух малышей")

# 5. бюджет
good = all(L.params_of(a_, L.H_for(a_, b_)) >= L.BUDGET[b_] > L.params_of(a_, L.H_for(a_, b_) - 1) for a_ in L.ARMS if a_ != "cellsh" for b_ in L.BUDGET)
good &= all(L.H_for("cellsh", b_) == L.H_for("cellsd", b_) and L.H_for("cellscut", b_) == L.H_for("cellsd", b_) and L.H_for("cut", b_) == L.H_for("talk", b_) for b_ in L.BUDGET)
for a_ in L.ARMS:  # число параметров по формуле = фактическое число весов
    nets = L.make(a_, 9, 0); ws = nets["ants"] if "ants" in nets else list({id(v): v for v in nets.values()}.values())
    good &= sum(v.size for k in ws for v in k.p.values()) == L.params_of(a_, 9)
check(good, "H — наименьший при бюджете (cellsh — H как у cellsd); параметры по формуле = число весов: " + "; ".join(f"{b_}: " + ", ".join(f"{a_} {L.H_for(a_, b_)}" for a_ in L.ARMS) for b_ in L.BUDGET))

# 7. контроли
nets = L.make("cellscut", 6, 4); ref = L.make("cellsd", 6, 4)
good = all(np.array_equal(nets[w].p[k], ref[w].p[k]) for w in "AB" for k in ref[w].p if k not in ("Wc", "bc"))
rng_, rs_ = np.random.default_rng([4, 1]), np.random.default_rng([4, 5])
for _ in range(30): L.train_step("cellscut", nets, {w: np.zeros(so.NT) for w in "AB"}, rng_, rs_)
good &= all(not nets[w].p[k].any() for w in "AB" for k in ("Wc", "bc")) and not np.array_equal(nets["A"].p["Wz"], ref["A"].p["Wz"])
check(good, "cellscut: веса GRU при рождении — как у cellsd того же сида; после 30 шагов выход сигнала — нули, остальное учится")
r = np.random.default_rng(10); ants10 = L.make("swarm10", 5, 0)["ants"]; a = r.integers(0, 10, (3, 6)); b = r.integers(0, 10, (3, 6)); ti = r.integers(0, so.NT, 6)
st, P = L.swarm_forward(ants10, a, b, ti, np.random.default_rng(7))
h10 = lambda i, t, side: st[i]["c"][t][0][:, so.D + so.NT + 11 * side: so.D + so.NT + 11 * side + 11].argmax(1)
good = all((h10(i, 0, s_) == 10).all() for i in range(8) for s_ in (0, 1)) and all((h10(i, t, 0) == st[(i - 1) % 8]["s"][t - 1]).all() and (h10(i, t, 1) == st[(i + 1) % 8]["s"][t - 1]).all() for i in range(8) for t in range(1, 4))
good &= all(0 <= st[i]["s"][t].min() and st[i]["s"][t].max() <= 9 for i in range(8) for t in range(3)) and len({int(x) for i in range(8) for t in range(3) for x in st[i]["s"][t]}) > 2
st, P = L.swarm_forward(ants10, a, b, ti, np.random.default_rng(7), greedy=True, mute=True)
good &= all((h10(i, t, s_) == 10).all() for i in range(8) for t in range(4) for s_ in (0, 1))
check(good, "swarm10: символы соседей из 10 с задержкой на шаг, на шаге 0 и без связи — «тишина» (10); выборка — в 0..9")

# 6. talk M = talk10 первой волны
with tempfile.TemporaryDirectory() as d:
    x1 = so.run("talk10", 3, 40, d, every=20); x2 = L.run("talk", "M", 3, 40, d, every=20)
    y1 = so.run("solo", 3, 40, d, every=20); y2 = L.run("solo", "M", 3, 40, d, every=20)
    z1 = so.run("cut10", 3, 40, d, every=20); z2 = L.run("cut", "M", 3, 40, d, every=20)
check(all(x1["curve"][i][q] == x2["curve"][i][q] for i in range(2) for q in ("in", "ood", "train_acc")), "talk при бюджете M = talk10 первой волны (40 шагов, бит в бит)")
check(all(y1["curve"][i][q] == y2["curve"][i][q] for i in range(2) for q in ("in", "ood", "train_acc")) and y1["params"] == y2["params"], "solo при бюджете M = solo первой волны (40 шагов, бит в бит)")
check(all(z1["curve"][i][q] == z2["curve"][i][q] for i in range(2) for q in ("in", "ood", "train_acc")) and z1["params"] == z2["params"], "cut при бюджете M = cut10 первой волны (40 шагов, бит в бит)")
check(x1["curve"][-1]["in_cut"] == x2["curve"][-1]["in_loss"] and x1["curve"][-1]["ood_cut"] == x2["curve"][-1]["ood_loss"], "потеря члена у talk при M = in_cut и ood_cut talk10 первой волны (бит в бит)")
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
