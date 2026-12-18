"""Проверяющий, LADDER-01 р3: путь te (L_int4, L_int4_rand) — скорость и бит в бит для поправки двумя скалярами (патч patch_ladder_te_r3.diff).
Сверка: Net.step как в kid/ladder.py против step_fast (та же формула, поправка на смещение — два скаляра на шаг), 300 шагов после
reinit_units на сети с историей и EWC; ещё t = 901 440 и 1 201 440 (как у снимка L3 и после области). Только этот процессор.
Запуск: PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 python3 te_bit_r3.py <папка kid>"""
import sys, os, time
sys.path.insert(0, os.path.abspath(sys.argv[1])); os.environ.setdefault("KID_TASKS", "matmul")
import numpy as np
import ladder as L


def step_fast(s, X, Y, w, lr, ewc=0.):
    g, P = s.grads(X, Y, w); s.t += 1
    if s.te is not None:
        a1, a2 = np.float32(1 - .9 ** s.t), np.float32(1 - .999 ** s.t)
        b1, b2 = np.float32(1 - .9 ** (s.t - s.te0)), np.float32(1 - .999 ** (s.t - s.te0))
    for k in s.p:
        if ewc and s.fisher is not None: g[k] = g[k] + ewc * s.fisher[k] * (s.p[k] - s.anchor[k])
        if s.mask is not None: g[k] = g[k] * s.mask[k]
        s.m[k] = .9 * s.m[k] + .1 * g[k]; s.v[k] = .999 * s.v[k] + .001 * g[k] ** 2
        if s.te is None: s.p[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)
        else:
            s.te[k] += 1; same = s.te[k] == s.t; c1 = np.where(same, a1, b1); c2 = np.where(same, a2, b2)
            s.p[k] -= lr * (s.m[k] / c1) / (np.sqrt(s.v[k] / c2) + 1e-8)
        if s.mask is not None: s.p[k] = np.where(s.mask[k] > 0, s.p[k], s.frozen[k])
    return P


rng = np.random.default_rng(11); base = L.Net(np.random.default_rng(1), 90); mem = []
for i in range(400):
    codes = [int(c) for c in rng.integers(0, 16, 32)]; X, Y = L.batch(rng, codes); base.step(X, Y, L.ONES, 1e-3, 20.); mem.append((codes, X.shape[0]))
base.consolidate(mem, np.random.default_rng(2))
L.reinit_units(base, np.random.default_rng(3), np.sort(np.random.default_rng(4).choice(90, 22, replace=False)))
te0 = base.t; a = L.copy_net(base); b = L.copy_net(base); b.te0 = te0
data = [L.batch(np.random.default_rng([9, i]), [int(c) for c in np.random.default_rng([8, i]).integers(16, 24, 32)]) for i in range(300)]
t0 = time.time()
for X, Y in data: a.step(X, Y, L.ONES, 1e-3, 20.)
ta = time.time() - t0; t0 = time.time()
for X, Y in data: step_fast(b, X, Y, L.ONES, 1e-3, 20.)
tb = time.time() - t0
same = all(np.array_equal(a.p[k], b.p[k]) and np.array_equal(a.m[k], b.m[k]) and np.array_equal(a.v[k], b.v[k]) and np.array_equal(a.te[k], b.te[k]) for k in L.Net.K)
print(f"бит в бит (веса, m, v, te; 300 шагов): {same}; мс на шаг: как в коде {ta / 300 * 1000:.2f}, два скаляра {tb / 300 * 1000:.2f}")
for T in (901440, 1201440):
    a2 = L.copy_net(base); b2 = L.copy_net(base); a2.t = b2.t = T; b2.te0 = T
    for kk in L.Net.K: a2.te[kk] = np.where(base.te[kk] == base.t, T, 0).astype(np.int64); b2.te[kk] = a2.te[kk].copy()
    for X, Y in data[:100]: a2.step(X, Y, L.ONES, 1e-3, 20.); step_fast(b2, X, Y, L.ONES, 1e-3, 20.)
    print(f"t = {T}: бит в бит после 100 шагов: {all(np.array_equal(a2.p[k], b2.p[k]) for k in L.Net.K)}")
print(open("/proc/cpuinfo").read().split("model name")[1].split("\n")[0].strip(": \t"), "| numpy", np.__version__)
