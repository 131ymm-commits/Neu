"""REG32-01 р2, проверяющий: thinkpre при инициализации kid/gru.py (bz = bn = 0, h_0 = 0).
Вопрос автора: верно ли «thinkpre = base с обучаемым h_0», а не только «первый шаг от числа не зависит».
Проверяю: (1) прямой ход thinkpre и base при инициализации; (2) первый градиент — какие ключи различаются;
(3) после k шагов Adam: h_1 = (1 − σ(bz))·tanh(bn) — каким становится «начальное состояние» и что меняется у смещений всех шагов.
python3 thinkpre_init.py <корень с kid/>"""
import os, sys
import numpy as np
ROOT = os.path.abspath(sys.argv[1]); sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32, kid2
from gru import GRU, sig
reg32.setup(210)
net_b = GRU(np.random.default_rng([90, 32])); net_p = GRU(np.random.default_rng([90, 32]))
T, a, b = reg32.numbers(np.random.default_rng(5), 32, nd=7); X = reg32.encode(a, b, T); Y = reg32.truth(a, b)
Pb = net_b.fwd(X)[1]; Pp = net_p.fwd(reg32.pad("thinkpre", X))[1]
print("1) прямой ход при инициализации: thinkpre == base бит в бит:", np.array_equal(Pb, Pp))
(cache_p, _), _ = net_p.fwd(reg32.pad("thinkpre", X)); h1 = cache_p[1][1]
print("   h_1 после пустого шага: max|h_1| =", float(np.abs(h1).max()), " (1 − σ(0))·tanh(0) = 0)")
w = np.ones(32, np.float32)
gb, _ = net_b.grads(X, Y, w); gp, _ = net_p.grads(reg32.pad("thinkpre", X), Y, w)
diff = {k: float(np.abs(gb[k] - gp[k]).max()) for k in GRU.K}
print("2) первый градиент: ключи, где thinkpre ≠ base:", {k: v for k, v in diff.items() if v > 0})
# 3) несколько шагов обучения на одних числах: насколько h_1 = (1−σ(bz))tanh(bn) отходит от 0 и как меняются смещения
rng = np.random.default_rng([90, 32, 1])
for it in range(1, 201):
    T, a, b = reg32.numbers(rng, 32); X = reg32.encode(a, b, T); Y = reg32.truth(a, b)
    net_b.step(X, Y, w, 1e-3); net_p.step(reg32.pad("thinkpre", X), Y, w, 1e-3)
    if it in (1, 10, 50, 200):
        h0 = (1 - sig(net_p.p["bz"])) * np.tanh(net_p.p["bn"])
        print(f"3) шаг {it}: |h_1| среднее {float(np.abs(h0).mean()):.4f}, наиб. {float(np.abs(h0).max()):.4f}; "
              f"|bn_thinkpre − bn_base| наиб. {float(np.abs(net_p.p['bn'] - net_b.p['bn']).max()):.4f}; "
              f"|Wz_thinkpre − Wz_base| наиб. {float(np.abs(net_p.p['Wz'] - net_b.p['Wz']).max()):.4f}")
