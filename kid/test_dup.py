"""Проверка удвоения kid/dup.py на заглушке (случайная GRU, случайные входы; без обучения на задачах — только механика).
1. Функция сохраняется: ответы до и после удвоения (оба вида α) совпадают до округления float32.
2. Сжатие на любую копию сразу после удвоения возвращает прежние веса.
3. Градиенты сразу после удвоения: сумма по копиям входных весов = прежний градиент; строки выходов у копий равны прежним.
4. Моменты Adam, важность и якорь EWC отображены по карте; якорь = весам, если до удвоения якорь = весам.
5. Мутанты карты (по одной правке) ловятся проверками 1–4.
6. Симметрия при Adam: α = ½ — копии остаются одинаковыми; α поэлементно — расходятся; α на нейрон — расхождение записывается (не утверждается заранее).
Запуск: python3 kid/test_dup.py (из корня репозитория)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import kid2
kid2.H = 90; kid2.IN = 49; kid2.C = 10
from gru import GRU
import dup

ok = True
def check(name, cond, extra=""):
    global ok; ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))


def fresh(seed=0):
    kid2.H = 90; r = np.random.default_rng(seed); n = GRU(r)
    for k in ("bz", "br", "bn", "bo"): n.p[k] = r.normal(0, .5, n.p[k].shape).astype(np.float32)  # смещения не нулевые — строже
    n.fisher = {k: np.abs(r.normal(0, 1, v.shape)).astype(np.float32) for k, v in n.p.items()}; n.anchor = {k: v.copy() for k, v in n.p.items()}
    n.m = {k: r.normal(0, 1e-3, v.shape).astype(np.float32) for k, v in n.p.items()}; n.v = {k: np.abs(r.normal(0, 1e-6, v.shape)).astype(np.float32) for k, v in n.p.items()}
    return n


def data(seed, T=7, n=64):
    r = np.random.default_rng(seed); X = np.zeros((T, n, kid2.IN), np.float32)
    for t in range(T): X[t, np.arange(n), r.integers(0, 10, n)] = 1; X[t, np.arange(n), 10 + r.integers(0, 10, n)] = 1
    X[:, np.arange(n), 20 + r.integers(0, 29, n)] = 1
    return X, r.integers(0, 10, n)


def preserved(mapf=None, split="rand"):
    n = fresh(1); X, Y = data(2); P0 = n.fwd(X)[1]; p0 = {k: v.copy() for k, v in n.p.items()}
    if mapf is None: dup.double(n, np.random.default_rng(3), split)
    else:
        A = dup.alphas(90, 10, np.random.default_rng(3), split); n.p = mapf(n.p, A); kid2.H = 180
    P1 = n.fwd(X)[1]; kid2.H = 90
    return float(np.abs(P1 - P0).max()), n, p0


# 1–2
for split in ("rand", "half"):
    d, n, p0 = preserved(split=split)
    check(f"1. функция сохраняется, α {split}", d < 1e-5, f"max|ΔP| = {d:.2e}")
    back = max(float(np.abs(dup.collapse(n.p, h)[k] - p0[k]).max() / (np.abs(p0[k]).max() + 1e-12)) for h in (0, 1) for k in p0)
    check(f"2. сжатие на копию A и B = прежние веса, α {split}", back < 1e-6, f"отн. откл. {back:.2e}")
    check(f"2б. расхождение копий сразу после удвоения = 0, α {split}", dup.wdiv(n.p) < 1e-6, f"{dup.wdiv(n.p):.2e}")

# 3: градиенты (вес примеров мал — без обрезки нормы 5)
n = fresh(4); X, Y = data(5); w = np.full(len(Y), 1e-3, np.float32)
g0, _ = n.grads(X, Y, w); dup.double(n, np.random.default_rng(6), "rand"); g1, _ = n.grads(X, Y, w); kid2.H = 90
H = 90; err = []
for k in dup.IN_K: err.append(np.abs(g1[k][:, :H] + g1[k][:, H:] - g0[k]).max() / np.abs(g0[k]).max())
for k in dup.B_K: err.append(np.abs(g1[k][:H] + g1[k][H:] - g0[k]).max() / np.abs(g0[k]).max())
for k in dup.U_K:
    err.append(np.abs(g1[k][:H, :H] + g1[k][:H, H:] - g0[k]).max() / np.abs(g0[k]).max())
    err.append(np.abs(g1[k][:H] - g1[k][H:]).max() / np.abs(g0[k]).max())
err.append(np.abs(g1["Wo"][:H] - g0["Wo"]).max() / np.abs(g0["Wo"]).max()); err.append(np.abs(g1["Wo"][H:] - g0["Wo"]).max() / np.abs(g0["Wo"]).max())
err.append(np.abs(g1["bo"] - g0["bo"]).max() / np.abs(g0["bo"]).max())
check("3. градиенты: сумма по копиям входов = прежний; выходы копий = прежний", max(err) < 1e-4, f"max отн. {max(err):.2e}")

# 4: моменты, важность, якорь
n = fresh(7); m0 = {k: v.copy() for k, v in n.m.items()}; F0 = {k: v.copy() for k, v in n.fisher.items()}
dup.double(n, np.random.default_rng(8), "rand"); kid2.H = 90
good = all(np.array_equal(n.m[k][:, :H], m0[k]) and np.array_equal(n.m[k][:, H:], m0[k]) for k in dup.IN_K)
good &= all(np.array_equal(n.m[k][:H, :H], m0[k]) and np.array_equal(n.m[k][H:, H:], m0[k]) for k in dup.U_K)
good &= np.array_equal(n.m["Wo"][:H], m0["Wo"]) and np.array_equal(n.m["Wo"][H:], m0["Wo"]) and np.array_equal(n.fisher["Wo"][H:], F0["Wo"])
good &= all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p)
check("4. моменты Adam и важность EWC скопированы; якорь EWC = весам после удвоения", good)

# 5: мутанты карты
def m_wo_whole(p, A):  # выходы в ответ не поделены
    q = dup._map(p, A); q["Wo"] = np.concatenate([p["Wo"], p["Wo"]], 0); return q
def m_u_axis(p, A):  # рекуррентные веса поделены по приёмнику, а не по источнику
    q = dup._map(p, A)
    for k in dup.U_K:
        u = np.concatenate([p[k], p[k]], 0); w1 = (A[k].T * u).astype(np.float32); q[k] = np.concatenate([w1, u - w1], 1)
    return q
def m_bias(p, A):  # смещения копии B не скопированы
    q = dup._map(p, A)
    for k in dup.B_K: q[k] = np.concatenate([p[k], np.zeros_like(p[k])])
    return q
def m_same(p, A):  # копии B та же доля α, а не 1 − α
    q = dup._map(p, A)
    for k in dup.U_K + ("Wo",): H_ = q[k].shape[0] // 2; q[k] = np.concatenate([q[k][:H_], q[k][:H_]], 0)
    return q
def m_in_swap(p, A):  # входы копии B взяты у соседнего нейрона
    q = dup._map(p, A)
    for k in dup.IN_K: q[k] = np.concatenate([p[k], np.roll(p[k], 1, 1)], 1)
    return q
killed = 0
for f in (m_wo_whole, m_u_axis, m_bias, m_same, m_in_swap):
    d = preserved(f)[0]; killed += d > 1e-3; print(f"    мутант {f.__name__}: max|ΔP| = {d:.2e}")
check("5. мутанты карты пойманы проверкой 1", killed == 5, f"{killed} из 5")

# 6: симметрия при Adam — 300 шагов на случайных батчах
def drift(split, per_neuron=False, steps=300):
    n = fresh(9); r = np.random.default_rng(10); A = dup.alphas(90, 10, np.random.default_rng(11), split)
    if per_neuron:
        for k in A: A[k] = np.repeat(A[k][:, :1], A[k].shape[1], 1)  # одно α на нейрон-источник
    n.p = dup._map(n.p, A); n.m = dup._map(n.m, None); n.v = dup._map(n.v, None); n.fisher = n.anchor = None; n.t = 1000; kid2.H = 180
    for i in range(steps):
        X, Y = data(1000 + i, T=int(r.integers(1, 8)), n=32); n.step(X, Y, np.ones(32, np.float32), 1e-3)
    kid2.H = 90; return dup.wdiv(n.p)
dh, dn, de = drift("half"), drift("rand", per_neuron=True), drift("rand")
check("6а. α = ½: копии остаются одинаковыми при Adam (300 шагов)", dh < 1e-6, f"расхождение {dh:.2e}")
check("6б. α поэлементно: копии расходятся", de > 1e-2, f"расхождение {de:.3f}")
print(f"    6в. α на нейрон (записывается): расхождение {dn:.3f}; поэлементно {de:.3f}")
# 7: контроль «новые нейроны» (fresh)
d, n, p0 = preserved(split="fresh")
check("7а. fresh: функция сохраняется", d < 1e-5, f"max|ΔP| = {d:.2e}")
back = max(float(np.abs(dup.old_only(n.p)[k] - p0[k]).max()) for k in p0)
check("7б. fresh: старые нейроны без новых = прежние веса", back == 0, f"{back:.2e}")
n = fresh(12); dup.double(n, np.random.default_rng(13), "fresh"); kid2.H = 90
z = all(not n.m[k][:, 90:].any() and not n.fisher[k][:, 90:].any() for k in dup.IN_K) and not n.m["Wo"][90:].any()
z &= all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p) and not n.p["Wo"][90:].any() and not n.p["Uz"][90:, :90].any()
check("7в. fresh: моменты и важность новых = 0, выходы новых = 0, якорь = весам", z)
X, Y = data(14); kid2.H = 180; g, _ = n.grads(X, Y, np.full(len(Y), 1e-3, np.float32)); kid2.H = 90
check("7г. fresh: градиент входов новых нейронов в первый шаг = 0, выходов — нет", not g["Wz"][:, 90:].any() and g["Wo"][90:].any())
# 8: мера плоского канала
for split, lo, hi in (("half", 1 - 1e-6, 1 + 1e-6), ("rand", 1, 1.5)):
    n = fresh(15); dup.double(n, np.random.default_rng(16), split); kid2.H = 90; cm, cx = dup.canc(n.p)
    check(f"8. канал сразу после удвоения, α {split}: {lo:.3f} ≤ среднее ≤ {hi:.3f}", lo <= cm <= hi, f"среднее {cm:.4f}, наиб. {cx:.4f}")
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
