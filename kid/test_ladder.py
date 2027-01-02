"""Заглушки kid/ladder.py (LADDER-01, план — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md). Только механика, без опыта.
python3 kid/test_ladder.py (из корня репозитория); код выхода 1 — провал."""
import os, sys, time
os.environ["KID_TASKS"] = "matmul"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import kid2
import ladder as L

ok = True
def check(name, cond, extra=""):
    global ok; ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))


def same(a, b): return all(np.array_equal(a[k], b[k]) for k in a)


# 1. Пачки как kid2.batch (TRAIN_D = 7, IN = 83)
kid2.TRAIN_D = 7; kid2.IN = L.IN; kid2.H = 90; kid2.C = 10
good = True
for s in range(20):
    codes = list(np.random.default_rng(s).integers(0, 29, 32))
    for nd in (None, 1, 3, 7, 10):
        X1, Y1 = kid2.batch(np.random.default_rng([s, 9]), codes, nd=nd); X2, Y2 = L.batch(np.random.default_rng([s, 9]), codes, nd=nd)
        good &= np.array_equal(X1, X2) and np.array_equal(Y1, Y2)
check("1. пачки совпадают с kid2.batch бит в бит", good)

# 2. Ответы всех 51 задачи — в 0..9 (длины 1–10), у каждой задачи больше одного ответа
bad = []
for c in range(51):
    ys = np.concatenate([L.batch(np.random.default_rng([c, T]), [c] * 200, nd=T)[1] for T in (1, 2, 3, 5, 7, 10)])
    if ys.min() < 0 or ys.max() > 9 or len(set(ys.tolist())) < 2: bad.append(c)
check("2. ответы задач в 0..9 и не постоянны", not bad, f"плохие: {bad}")

# 3. Сеть = gru.GRU (чтение от старшей цифры — разворот входа) бит в бит: fwd, grads, шаги с EWC, консолидация
from gru import GRU
g = GRU(np.random.default_rng(1)); n = L.Net(p={k: v.copy() for k, v in g.p.items()})
X, Y = L.batch(np.random.default_rng(2), list(range(29)) + [0, 1, 2], nd=5); Xr = np.ascontiguousarray(X[::-1])
check("3а. fwd совпадает", np.array_equal(g.fwd(Xr)[1], n.fwd(X)[1]))
gg, _ = g.grads(Xr, Y, L.ONES); gn, _ = n.grads(X, Y, L.ONES); check("3б. grads совпадают", same(gg, gn))
r = np.random.default_rng(3); fis = {k: np.abs(r.normal(0, 1e-3, v.shape)).astype(np.float32) for k, v in g.p.items()}
g.fisher = {k: v.copy() for k, v in fis.items()}; g.anchor = {k: v + .01 for k, v in g.p.items()}
n.fisher = {k: v.copy() for k, v in fis.items()}; n.anchor = {k: v + .01 for k, v in n.p.items()}
for i in range(5):
    Xi, Yi = L.batch(np.random.default_rng([4, i]), [i % 29] * 32); g.step(np.ascontiguousarray(Xi[::-1]), Yi, L.ONES, 1e-3, 20.); n.step(Xi, Yi, L.ONES, 1e-3, 20.)
check("3в. пять шагов Adam с EWC совпадают (веса, m, v)", same(g.p, n.p) and same(g.m, n.m) and same(g.v, n.v) and g.t == n.t)
mem_n = [L.batch(np.random.default_rng([5, i]), [i % 16] * 32) for i in range(60)]; mem_g = [(np.ascontiguousarray(a[::-1]), b) for a, b in mem_n]
g.consolidate(mem_g, np.random.default_rng(6)); n.consolidate(mem_n, np.random.default_rng(6), make=lambda rr, m: m)
check("3г. консолидация совпадает (важность, якорь)", same(g.fisher, n.fisher) and same(g.anchor, n.anchor))

# 4. Дневные уроки не зависят от состояния ветви
rec = {}
orig = L.lessons
def spy(tag):
    def f(r, new, old, s):
        out = orig(r, new, old, s); rec.setdefault(tag, []).append((tuple(out[0]), out[1].tobytes(), out[2].tobytes())); return out
    return f
old_day = L.DAY; L.DAY = 640  # 20 пачек в сутки — только для заглушки
for tag, seed_net in (("a", 11), ("b", 12)):
    L.lessons = spy(tag); net = L.Net(np.random.default_rng(seed_net), 90 if tag == "a" else 120)
    L.live_day(net, L.new_state(), 77, 1, "base" if tag == "a" else "R90", 0, L.AREAS[1], L.CHILD, .5)
L.lessons = orig
check("4. дневные пачки одинаковы у ветвей разного размера и состояния", rec["a"] == rec["b"] and len(rec["a"]) == 20)
fr = np.mean([sum(c in L.AREAS[1] for c in codes) / 32 for codes, _, _ in rec["a"]])
check("4б. доля новой области в пачках около ½", abs(fr - .5) < .1, f"{fr:.3f}")

# 5. Рост свежими нейронами: функция сохранена, Adam сброшен, важность новых 0, старая — как была
def trained(seed=21, H=90, days=1):
    net = L.Net(np.random.default_rng(seed), H); st = L.new_state()
    for d in range(days): L.live_day(net, st, seed, 0, "child", d, L.CHILD, [], 1.)
    return net, st
net, st = trained(); pr = L.probe_set(L.CHILD); P0 = [net.fwd(Xp)[1] for Xp, _ in pr]; F0 = {k: v.copy() for k, v in net.fisher.items()}
L.grow_fresh(net, np.random.default_rng(22), 30)
dP = max(float(np.abs(net.fwd(Xp)[1] - p0).max()) for (Xp, _), p0 in zip(pr, P0))
ne = L.new_entries(90, 120)
check("5а. рост сохраняет функцию", dP < 1e-5, f"max|ΔP| {dP:.2e}")
check("5б. Adam сброшен по новой форме (t = 0, m = v = 0)", net.t == 0 and all(not net.m[k].any() and net.m[k].shape == net.p[k].shape for k in net.p))
check("5в. важность новых записей 0, старых — прежняя", all(not net.fisher[k][ne[k]].any() for k in net.p)
      and all(np.array_equal(net.fisher[k][tuple(slice(0, d) for d in F0[k].shape)], F0[k]) for k in net.p))
check("5г. связи новые → старые и выходы новых — 0", all(not net.p[k][90:, :90].any() for k in L.U_K) and not net.p["Wo"][90:].any())

# 6. Заморозка (а): старые записи не меняются ни на бит, новые учатся; повторный рост морозит и прошлых новых
net, st = trained(31); L.grow_fresh(net, np.random.default_rng(32), 30, freeze=True); p0 = {k: v.copy() for k, v in net.p.items()}
L.DAY = 640; L.live_day(net, st, 31, 1, "a_freeze", 0, L.AREAS[1], L.CHILD, .5)
old_same = all(np.array_equal(net.p[k][:, :90], p0[k][:, :90]) for k in L.IN_K + L.U_K) and all(np.array_equal(net.p[k][:90], p0[k][:90]) for k in L.B_K) \
    and np.array_equal(net.p["Wo"][:90], p0["Wo"][:90]) and np.array_equal(net.p["bo"], p0["bo"]) and all(not net.p[k][90:, :90].any() for k in L.U_K)
new_moved = all(not np.array_equal(net.p[k][:, 90:], p0[k][:, 90:]) for k in L.IN_K + L.U_K) and not np.array_equal(net.p["Wo"][90:], p0["Wo"][90:])
check("6а. заморозка: старые записи бит в бит, новые учатся", old_same and new_moved)
p1 = {k: v.copy() for k, v in net.p.items()}; L.grow_fresh(net, np.random.default_rng(33), 30, freeze=True)
L.live_day(net, st, 31, 2, "a_freeze", 0, L.AREAS[2], L.CHILD + L.AREAS[1], .5)
check("6б. второй рост морозит нейроны первого роста", all(np.array_equal(net.p[k][:, :120], p1[k][:, :120]) for k in L.IN_K) and np.array_equal(net.p["Wo"][:120], p1["Wo"][:120]))

# 7. Рост копиями: функция сохранена; важность копий 0
net, st = trained(41); P0 = [net.fwd(Xp)[1] for Xp, _ in pr]; idx = L.grow_dup(net, np.random.default_rng(42), 30)
dP = max(float(np.abs(net.fwd(Xp)[1] - p0).max()) for (Xp, _), p0 in zip(pr, P0))
check("7а. копии сохраняют функцию", dP < 1e-5, f"max|ΔP| {dP:.2e}")
check("7б. важность копий 0, Adam сброшен", all(not net.fisher[k][L.new_entries(90, 120)[k]].any() for k in net.p) and net.t == 0)

# 8. Сжатие с шумом: p' = 0,6·p + 0,01·q (q — новая начальная сеть того же потока)
net, st = trained(51); p0 = {k: v.copy() for k, v in net.p.items()}; L.shrink_perturb(net, np.random.default_rng(52))
q = L.init_p(np.random.default_rng(52), 90)
check("8. сжатие с шумом по формуле, Adam сброшен, якорь = веса",
      all(np.allclose(net.p[k], .6 * p0[k] + .01 * q[k], atol=1e-7) for k in net.p) and net.t == 0 and same(net.anchor, net.p))

# 9. Равная порча: KL как у цели, норма каждого тензора сохранена
net, st = trained(61); trial = L.copy_net(net); P0 = [net.fwd(Xp)[1] for Xp, _ in pr]; L.shrink_perturb(trial, np.random.default_rng(62))
target = L.kl_damage(P0, trial, pr); n0 = {k: np.linalg.norm(v) for k, v in net.p.items()}
sg, got = L.match_damage(net, target, pr, np.random.default_rng(63))
check("9а. равная порча: KL совпал с целью (±2 %)", abs(got - target) <= .02 * target, f"цель {target:.4f}, вышло {got:.4f}, σ {sg:.3f}")
check("9б. нормы тензоров сохранены", all(abs(np.linalg.norm(net.p[k]) - n0[k]) <= 1e-4 * max(n0[k], 1e-6) for k in net.p))

# 10. Норма к свежей и обратная доза
net, st = trained(71); p0 = {k: v.copy() for k, v in net.p.items()}; fac = L.norm_scale(net, np.random.default_rng(72)); q = L.init_p(np.random.default_rng(72), 90)
check("10а. матрицы — к норме свежей сети, смещения не тронуты",
      all(abs(np.linalg.norm(net.p[k]) / np.linalg.norm(q[k]) - 1) < 1e-5 for k in L.W_MAT) and all(np.array_equal(net.p[k], p0[k]) for k in L.B_K + ("bo",)))
net2 = L.Net(p={k: v.copy() for k, v in p0.items()}); L.norm_scale(net2, np.random.default_rng(72), up=True)
check("10б. обратная доза: норма вверх во столько же раз", all(abs(np.linalg.norm(net2.p[k]) * np.linalg.norm(q[k]) / np.linalg.norm(p0[k]) ** 2 - 1) < 1e-5 for k in L.W_MAT))

# 11. Переинициализация нейронов: входы заново, выходы 0, Adam и важность этих записей 0, прочее не тронуто
net, st = trained(81); p0 = {k: v.copy() for k, v in net.p.items()}; m0 = {k: v.copy() for k, v in net.m.items()}; idx = np.array([3, 17, 40])
L.reinit_units(net, np.random.default_rng(82), idx); rest = np.setdiff1d(np.arange(90), idx)
c1 = all(not net.p[k][idx, :].any() for k in L.U_K) and not net.p["Wo"][idx].any() and all(not net.p[k][idx].any() for k in L.B_K)
c2 = all(np.array_equal(net.p[k][np.ix_(rest, rest)], p0[k][np.ix_(rest, rest)]) for k in L.U_K) and all(np.array_equal(net.p[k][:, rest], p0[k][:, rest]) for k in L.IN_K)
c3 = all(not net.m[k][:, idx].any() for k in L.IN_K) and all(np.array_equal(net.m[k][:, rest], m0[k][:, rest]) for k in L.IN_K) and all(not net.fisher[k][:, idx].any() for k in L.IN_K)
check("11. переинициализация по правилу", c1 and c2 and c3)

# 12. Повтор бит в бит; 13. замедленная копия делает 1/k шагов; 14. без тормозов важности нет; 15. маска R90dmg держит половину весов
a, _ = trained(91, days=2); b, _ = trained(91, days=2); check("12. два прогона совпадают бит в бит", L.fp(a) == L.fp(b))
for k_ in (2, 4):  # замедление — целыми сутками: за 4 суток учатся 4/k, на каждую консолидацию — полные сутки шагов
    ncons = [0]; _c = L.Net.consolidate
    def _sc(s_, mem, r_, make=None, _c=_c): ncons[0] += 1; return _c(s_, mem, r_, make)
    L.Net.consolidate = _sc; net = L.Net(np.random.default_rng(92), 90); st = L.new_state()
    L.period(net, st, 92, 1, "R90", 4, L.AREAS[1], L.CHILD, .5, slow=k_); L.Net.consolidate = _c
    check(f"13. замедленная копия k = {k_}: шагов {net.t} = {4 // k_} суток × {2 * (L.DAY // L.B)}, консолидаций {ncons[0]}",
          net.t == (4 // k_) * 2 * (L.DAY // L.B) and ncons[0] == 4 // k_)
net = L.Net(np.random.default_rng(93), 90); L.live_day(net, L.new_state(), 93, 11, "LR90nb", 0, L.AREAS[1], [], 1., brakes=False)
check("14. без тормозов важность EWC не копится", net.fisher is None)
net = L.Net(np.random.default_rng(94), 90); rm = np.random.default_rng(95); net.mask = {k: (rm.random(v.shape) < .5).astype(np.float32) for k, v in net.p.items()}
net.frozen = {k: v.copy() for k, v in net.p.items()}; L.live_day(net, L.new_state(), 94, 1, "R90dmg", 0, L.AREAS[1], L.CHILD, .5)
check("15. замороженная половина весов не меняется", all(np.array_equal(net.p[k][net.mask[k] == 0], net.frozen[k][net.mask[k] == 0]) for k in net.p))

# 16. Наборы замеров: детерминированы и не совпадают с потоками уроков; угадывание — доля самого частого ответа
s1 = L._evalset("curve", [16, 17]); L._SETS.clear(); s2 = L._evalset("curve", [16, 17])
check("16а. наборы замеров детерминированы", all(np.array_equal(a_[0], b_[0]) for a_, b_ in zip(s1, s2)))
ch = L.chance([1, 19]); check("16б. угадывание: a > b около ½, палиндром — доля самого частого", .4 < ch["1"] < .6 and ch["19"] >= .5, str(ch))

# 17. Зонд случайных меток: свежая сеть заучивает (кривая растёт)
L.DAY = old_day
net = L.Net(np.random.default_rng(96), 90); cz = L.probe(net, 96, 400)
check("17. зонд: точность заучивания растёт", cz[-1] > cz[0] + .1, f"{cz[0]:.3f} → {cz[-1]:.3f}")

# 18. Свой счётчик поправки Adam после reinit_units (р2 № 10): несброшенные записи — тот же шаг бит в бит, что по общему счётчику;
#     сброшенная запись на первом шаге сдвигается на lr (как у свежей сети), а не на ≈ 3,16·lr
net, st = trained(98, days=1); L.DAY = old_day; X, Y = L.batch(np.random.default_rng(99), [3] * 40)
idx = np.array([1, 5]); a_ = L.copy_net(net); L.reinit_units(a_, np.random.default_rng(100), idx)
b_ = L.copy_net(a_); b_.te = None  # тот же сброс, но поправка по общему счётчику
pa0 = {k: v.copy() for k, v in a_.p.items()}; a_.step(X, Y, np.ones(40, np.float32), 1e-3); b_.step(X, Y, np.ones(40, np.float32), 1e-3)
same = all(np.array_equal(a_.p[k][a_.te[k] == a_.t], b_.p[k][a_.te[k] == a_.t]) for k in L.Net.K)
dW = np.abs(a_.p["Wo"][idx, :] - pa0["Wo"][idx, :]); moved = dW[dW > 0]  # выходы сброшенных: у входов градиента ещё нет (выходы 0)
check("18. reinit: несброшенные записи — шаг бит в бит как без своего счётчика; сброшенные — первый шаг ≈ lr", same and len(moved) > 0 and np.abs(moved / 1e-3 - 1).max() < .01,
      f"сдвиг сброшенных / lr: {moved.min() / 1e-3:.3f}–{moved.max() / 1e-3:.3f}; без своего счётчика: {np.abs(b_.p['Wo'][idx, :] - pa0['Wo'][idx, :]).max() / 1e-3:.2f}")
c_ = L.copy_net(a_); check("18б. copy_net копирует свой счётчик", c_.te is not None and all(np.array_equal(c_.te[k], a_.te[k]) for k in L.Net.K))
# 19. Один поток роста у a_freeze и a_grow (р2 № 15): новые нейроны одинаковы, разница — только заморозка
nf, nfs = L.copy_net(net), L.copy_state(st); ng, ngs = L.copy_net(net), L.copy_state(st)
L.entry("a_freeze", nf, nfs, 7, 1, list(L.CHILD)); L.entry("a_grow", ng, ngs, 7, 1, list(L.CHILD))
check("19. a_freeze и a_grow получают одних и тех же новых нейронов", all(np.array_equal(nf.p[k], ng.p[k]) for k in L.Net.K) and nf.mask is not None and ng.mask is None)
# 20. lifeA + lifeB = life: те же ветви, ссылки и ветви без области, без повторов
A, B, F = L.LIFE_PARTS["lifeA"], L.LIFE_PARTS["lifeB"], L.LIFE_PARTS["life"]
check("20. деление «жизни»: lifeA ∪ lifeB = life, пересечений нет; R90dmg — в lifeB",
      sorted(A[0] + B[0]) == sorted(F[0]) and not set(A[0]) & set(B[0]) and sorted(A[1] + B[1]) == sorted(F[1]) and sorted(A[2] + B[2]) == sorted(F[2])
      and not set(A[2]) & set(B[2]) and B[3] and not A[3] and B[0][0] == "base")

# 21. Поправка Adam двумя скалярами (проверяющий, р3 № 6) — бит в бит как прежняя степень по каждой записи (код до р3, дословно ниже).
#     Идёт в каждом задании, то есть на том процессоре, что достался раннеру (на AMD патч проверяющий не сверял).
def old_step(s_, X_, Y_, w_, lr_, ewc=0.):
    g_, P_ = s_.grads(X_, Y_, w_); s_.t += 1
    for k in s_.p:
        if ewc and s_.fisher is not None: g_[k] = g_[k] + ewc * s_.fisher[k] * (s_.p[k] - s_.anchor[k])
        if s_.mask is not None: g_[k] = g_[k] * s_.mask[k]
        s_.m[k] = .9 * s_.m[k] + .1 * g_[k]; s_.v[k] = .999 * s_.v[k] + .001 * g_[k] ** 2
        s_.te[k] += 1
        c1 = np.where(s_.te[k] == s_.t, 1 - .9 ** s_.t, 1 - .9 ** s_.te[k]).astype(np.float32)
        c2 = np.where(s_.te[k] == s_.t, 1 - .999 ** s_.t, 1 - .999 ** s_.te[k]).astype(np.float32)
        s_.p[k] -= lr_ * (s_.m[k] / c1) / (np.sqrt(s_.v[k] / c2) + 1e-8)
    return P_
res21 = []
for t0 in (None, 901440, 1201440):
    base_, _ = trained(101, days=1); L.DAY = old_day
    if t0 is not None: base_.t = t0
    L.reinit_units(base_, np.random.default_rng(102), np.arange(0, 90, 4)); na, nb = L.copy_net(base_), L.copy_net(base_)
    for i in range(300):
        Xi, Yi = L.batch(np.random.default_rng([103, i]), [int(c) for c in np.random.default_rng([104, i]).choice(L.CHILD + L.AREAS[1], 32)])
        na.step(Xi, Yi, L.ONES, 1e-3, 20. if na.fisher is not None else 0.); old_step(nb, Xi, Yi, L.ONES, 1e-3, 20. if nb.fisher is not None else 0.)
    res21.append(all(np.array_equal(na.p[k], nb.p[k]) and np.array_equal(na.m[k], nb.m[k]) and np.array_equal(na.v[k], nb.v[k]) for k in L.Net.K) and na.t == nb.t)
check("21. поправка Adam двумя скалярами = прежняя степень по записям, бит в бит (300 шагов; t сброса — после суток, 901 440, 1 201 440)", all(res21), str(res21))
# 22. LR90alt (нуль шкалы В3 в «причине»): своё зерно и свой поток ночи; LR90 и LR90nb — прежнее зерно
f90, f90nb, falt = (L.fp(L.fresh_learn_net(5, a_)) for a_ in ("LR90", "LR90nb", "LR90alt"))
check("22. свежие сети «причины»: LR90 = LR90nb (прежнее зерно), LR90alt — другая; номера ветвей ARM не повторяются",
      f90 == f90nb and falt != f90 and len(set(L.ARM.values())) == len(L.ARM) and "LR90alt" in L.ARM)
# 23. Угадывание на наборе вне диапазона (10 цифр) считается своим набором
cho = L.chance([1, 19], "ood"); chr_ = L.chance([1, 19])
check("23. угадывание ood — свой набор: доли в (0, 1]; палиндром на 10 цифрах угадывается чаще, чем на длинах 1–7",
      all(0 < v <= 1 for v in cho.values()) and set(cho) == set(chr_) and cho["19"] > chr_["19"], f"ood {cho}, ret {chr_}")

# время шага (для оценки задания; не проверка)
net = L.Net(np.random.default_rng(97), 90); st = L.new_state(); t0 = time.time(); L.live_day(net, st, 97, 1, "R90", 0, L.AREAS[1], L.CHILD, .5)
print(f"время суток (626 шагов, H 90): {time.time() - t0:.2f} с → {1000 * (time.time() - t0) / 626:.2f} мс на шаг")
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
