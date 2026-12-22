"""Проверка kid/genome.py на заглушке (случайная GRU, случайные входы; без обучения на задачах — только механика).
1. Малое удвоение всех нейронов = dup.double бит в бит (тот же поток α).
2. Малое удвоение части нейронов сохраняет функцию; моменты и якорь — по карте.
3. Слияние одинаковых копий (α = ½) возвращает прежние веса и функцию; remap номеров пар.
4. Сжатие по парам при полном удвоении = dup.collapse (A и B).
5. «Экспрессия» пар сразу после удвоения = 0; канал при α = ½ = 1.
6. Мутации: доля выключенных связей ≈ μ; выключенные связи = 0.
7. Мутанты: слияние без сложения выходов и малое удвоение без деления выходов ловятся проверкой функции.
Запуск: python3 kid/test_genome.py (из корня репозитория)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import kid2
kid2.H = 90; kid2.IN = 49; kid2.C = 10
from gru import GRU
import dup, genome

ok = True
def check(name, cond, extra=""):
    global ok; ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))


def fresh(seed=0):
    kid2.H = 90; r = np.random.default_rng(seed); n = GRU(r)
    for k in ("bz", "br", "bn", "bo"): n.p[k] = r.normal(0, .5, n.p[k].shape).astype(np.float32)
    n.fisher = {k: np.abs(r.normal(0, 1, v.shape)).astype(np.float32) for k, v in n.p.items()}; n.anchor = {k: v.copy() for k, v in n.p.items()}
    n.m = {k: r.normal(0, 1e-3, v.shape).astype(np.float32) for k, v in n.p.items()}; n.v = {k: np.abs(r.normal(0, 1e-6, v.shape)).astype(np.float32) for k, v in n.p.items()}
    return n


def data(seed, T=7, n=64):
    r = np.random.default_rng(seed); X = np.zeros((T, n, kid2.IN), np.float32)
    for t in range(T): X[t, np.arange(n), r.integers(0, 10, n)] = 1; X[t, np.arange(n), 10 + r.integers(0, 10, n)] = 1
    X[:, np.arange(n), 20 + r.integers(0, 29, n)] = 1
    return X, r.integers(0, 10, n)


def P(n, X): kid2.H = n.p["Wo"].shape[0]; return n.fwd(X)[1]


X, _ = data(1)
# 1
a, b = fresh(2), fresh(2); dup.double(a, np.random.default_rng(3), "rand"); kid2.H = 90; genome.dup_subset(b, np.random.default_rng(3), np.arange(90))
same = all(np.array_equal(a.p[k], b.p[k]) and np.array_equal(a.m[k], b.m[k]) and np.array_equal(a.anchor[k], b.anchor[k]) for k in a.p)
check("1. малое удвоение всех = dup.double бит в бит (веса, моменты, якорь)", same)
# 2
n = fresh(4); P0 = P(n, X); idx = np.array([3, 17, 40, 41, 88]); pr = genome.dup_subset(n, np.random.default_rng(5), idx); d = float(np.abs(P(n, X) - P0).max())
check("2. малое удвоение 5 нейронов: функция сохранена, H 95, пары", d < 1e-5 and n.p["Wo"].shape[0] == 95 and pr == [(3, 90), (17, 91), (40, 92), (41, 93), (88, 94)], f"max|ΔP| {d:.1e}")
check("2б. моменты копий = моменты оригиналов; якорь = весам", np.array_equal(n.m["Wz"][:, 90:], n.m["Wz"][:, idx]) and all(np.array_equal(n.anchor[k], n.p[k]) for k in n.p))
# 3
n = fresh(6); p0 = {k: v.copy() for k, v in n.p.items()}; P0 = P(n, X); pr = genome.dup_subset(n, None, np.arange(0, 90, 3), "half")
rest = genome.merge_pairs(n, pr, pr); back = max(float(np.abs(n.p[k] - p0[k]).max()) for k in p0)
check("3. слияние одинаковых копий: прежние веса и функция", back == 0 and float(np.abs(P(n, X) - P0).max()) < 1e-6 and rest == [], f"откл. весов {back:.1e}")
check("3б. remap: пары после удаления 91 и 93", genome.remap([(1, 90), (2, 92), (5, 94)], [91, 93]) == [(1, 90), (2, 91), (5, 92)])
n = fresh(7); pr = genome.dup_subset(n, np.random.default_rng(8), np.arange(10)); rest = genome.merge_pairs(n, pr, pr[::2])
check("3в. слияние части пар: H и оставшиеся пары", n.p["Wo"].shape[0] == 95 and rest == [(1, 90), (3, 91), (5, 92), (7, 93), (9, 94)], str(rest))
# 4
n = fresh(9); dup.double(n, np.random.default_rng(10), "rand"); kid2.H = 90
for _ in range(3):  # немного разведём копии
    for k in n.p: n.p[k] = n.p[k] + np.random.default_rng(11).normal(0, .01, n.p[k].shape).astype(np.float32)
pairs = [(j, j + 90) for j in range(90)]
eq = all(np.allclose(genome.collapse_pairs(n.p, pairs, kk)[k], dup.collapse(n.p, h)[k], atol=1e-6) for kk, h in (("A", 0), ("B", 1)) for k in n.p)
check("4. сжатие по парам = dup.collapse (A и B) при полном удвоении", eq)
# 5
n = fresh(12); pr = genome.dup_subset(n, np.random.default_rng(13), np.arange(90)); kid2.H = 180; hT = n.fwd(X)[0][1]
check("5. «экспрессия» пар сразу после удвоения = 0", float(genome.expr_div(hT, pr).max()) < 1e-5, f"{float(genome.expr_div(hT, pr).max()):.1e}")
n = fresh(14); pr = genome.dup_subset(n, None, np.arange(90), "half"); cm, cx = genome.canc_pairs(n.p, pr)
check("5б. канал при α = ½ = 1", abs(cm - 1) < 1e-6 and abs(cx - 1) < 1e-6, f"{cm:.6f}")
# 6
n = fresh(15); ms = genome.masks_new(n.p); genome.knock(n.p, ms, np.random.default_rng(16), .01); kf = genome.knocked(ms)
check("6. мутации: доля выключенных ≈ μ = 0,01; выключенные связи = 0", abs(kf - .01) < .002 and all(not n.p[k][~ms[k]].any() for k in ms), f"{kf:.4f}")
# 7: мутанты
def mut_merge_noadd(net, pairs, merge):  # копия теряется без передачи выходов
    dead = [b for _, b in merge]; net.p = genome._drop(net.p, dead); kid2.H = net.p["Wo"].shape[0]
n = fresh(17); P0 = P(n, X); pr = genome.dup_subset(n, np.random.default_rng(18), np.arange(0, 90, 2)); mut_merge_noadd(n, pr, pr); d1 = float(np.abs(P(n, X) - P0).max())
def mut_smap(p, idx, A): return genome._smap(p, idx, None)  # выходы не поделены, а скопированы
n = fresh(19); P0 = P(n, X); n.p = mut_smap(n.p, np.arange(0, 90, 2), None); d2 = float(np.abs(P(n, X) - P0).max())
check("7. мутанты пойманы проверкой функции", d1 > 1e-3 and d2 > 1e-3, f"{d1:.2e}, {d2:.2e}")
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
