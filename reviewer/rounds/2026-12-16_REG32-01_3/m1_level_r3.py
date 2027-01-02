"""REG32-01 р3, проверяющий: уровень правила М1 «помогает» (kid/reg32_read.py, m1_helps) на одной разности без эффекта.
Независимый счёт мимо table_null_mc.py автора. Свойство нуля: при обмениваемых X и Y у каждого сида P(только X) = P(только Y),
поэтому при N несовпавших сидах раскладка — Bin(N, 1/2) при любой неоднородности сидов. Уровень = Σ_n P(N = n) · L(n),
L(n) = P(правило | n несовпавших). Отсюда:
  (1) однородные сиды, ρ 0: N ~ Bin(10, 2p1), p1 = q(1 − q) ∈ [0; 0,25] — сетка по q с шагом 0,001;
  (2) модель автора с ρ > 0 (латентный сдвиг сида): q_s = Φ((c − √ρ·w_s)/√(1 − ρ)), N — пуассон-биномиальное; интеграл — Монте-Карло по w (20 000 наборов сидов);
  (3) неоднородные сиды без модели: k сидов «на грани» (каждая ветвь решает с 1/2 независимо), 10 − k решены или не решены обеими;
  (4) наибольший уровень при любых p_disc сида ≤ 1/2 (обмениваемость даёт p_disc ≤ 1/2): перебор по сетке плюс k-подходы.
Прежнее правило — «n10 − n01 ≥ 3» (до р2) — для сравнения тем же счётом.
python3 m1_level_r3.py <корень снимка с kid/>"""
import math, os, sys
import numpy as np
from statistics import NormalDist
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
ND = NormalDist()
def L_new(n): return sum(math.comb(n, a) for a in range(n + 1) if RD.m1_helps(a, n - a)) / 2 ** n
def L_old(n): return sum(math.comb(n, a) for a in range(n + 1) if a - (n - a) >= 3) / 2 ** n
LN = [L_new(n) for n in range(11)]; LO = [L_old(n) for n in range(11)]
print("L(n) — уровень при n несовпавших сидах, новое правило:", [round(x, 4) for x in LN])
print("L(n), прежнее «≥ 3 больше»:", [round(x, 4) for x in LO])
def level_pb(pd, L):
    """pd — вероятности несовпадения по 10 сидам; N — пуассон-биномиальное (свёртка)."""
    dist = np.zeros(11); dist[0] = 1.
    for p in pd:
        dist = np.concatenate([dist * (1 - p), [0.]])[:11] + np.concatenate([[0.], dist * p])[:11]
    return float(np.dot(dist, L))
# (1) однородные сиды, ρ 0
best = (0, 0)
for q in np.arange(0.001, 0.5001, 0.001):
    v = level_pb([2 * q * (1 - q)] * 10, LN)
    if v > best[0]: best = (v, q)
print(f"(1) однородные сиды, ρ 0: наибольший уровень нового правила {best[0]:.5f} при q {best[1]:.3f}; "
      f"при q 0,2 — {level_pb([.32] * 10, LN):.4f}; прежнее при q 0,5 — {level_pb([.5] * 10, LO):.4f}")
for q in (.05, .1, .2, .3, .4, .5): print(f"    q {q}: новое {level_pb([2*q*(1-q)]*10, LN):.4f}, прежнее {level_pb([2*q*(1-q)]*10, LO):.4f}")
# (2) модель автора с ρ > 0
rng = np.random.default_rng(31216); W = rng.normal(size=(100000, 10))
print("(2) модель автора (латентный сдвиг сида), Монте-Карло по w, 20 000 наборов сидов:")
for rho in (0., .25, .5, .75):
    row = []
    for q in (.1, .2, .3, .4, .5):
        c = ND.inv_cdf(q); qs = np.vectorize(ND.cdf)((c - math.sqrt(rho) * W[:20000]) / math.sqrt(1 - rho)) if rho > 0 else np.full((20000, 10), q)
        pdisc = 2 * qs * (1 - qs)
        # пуассон-биномиальное по строкам
        dist = np.zeros((len(pdisc), 11)); dist[:, 0] = 1.
        for j in range(10):
            p = pdisc[:, j:j + 1]; dist = np.concatenate([dist * (1 - p), np.zeros((len(p), 1))], 1)[:, :11] + np.concatenate([np.zeros((len(p), 1)), dist * p], 1)[:, :11]
        row.append(f"q {q}: {float((dist @ np.array(LN)).mean()):.4f}")
    print(f"    ρ {rho}: " + "; ".join(row))
# (3) k сидов «на грани»
print("(3) k сидов на грани (p_disc 1/2), прочие решены или не решены обеими ветвями:")
print("    " + "; ".join(f"k {k}: {level_pb([.5] * k + [0.] * (10 - k), LN):.4f}" for k in range(1, 11)))
# (4) наибольший уровень при p_disc ≤ 1/2: перебор по сетке одинаковых p на k сидах
b4 = (0, None)
for k in range(1, 11):
    for p in np.arange(0.01, 0.5001, 0.01):
        v = level_pb([p] * k + [0.] * (10 - k), LN)
        if v > b4[0]: b4 = (v, (k, round(float(p), 2)))
print(f"(4) наибольший уровень при p_disc сида ≤ 1/2 (k одинаковых сидов, сетка 0,01): {b4[0]:.4f} при (k, p_disc) = {b4[1]}")
