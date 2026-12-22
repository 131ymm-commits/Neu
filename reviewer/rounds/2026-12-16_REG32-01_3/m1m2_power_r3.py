"""REG32-01 р3, проверяющий: что ловит М2, когда М2 связана с решённостью, и что новое правило М1 теряет против прежнего.
Модель одной разности X − Y по 10 сидам (парный план). Решённость — латентная модель автора (table_null_mc.py): z = √ρ·w_сида + √(1 − ρ)·e_ветви,
ветвь решает сид при z < Φ⁻¹(q_ветви). М2 сида — Δ·решён + шум ветви N(0, σ²) (+ δ у X — непрерывная добавка без решения);
общий сдвиг сида сокращается в парной разности. Δ — разрыв М2 решённого и нерешённого сида (по json сухих прогонов и школы — 0,4–0,75:
решённый ≈ 0,85, нерешённый 0,1–0,4; это допущение, пилота нет). «Помогает» по М2 — парный 95 % интервал выше 0, как helps() сводки
(tq из kid/tstat.py, df 9). М1 — m1_helps() сводки (новое) и «n10 − n01 ≥ 3» (прежнее).
python3 m1m2_power_r3.py <корень снимка с kid/>"""
import math, os, sys
import numpy as np
from statistics import NormalDist
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
from tstat import tq
T = tq(.975, 9); ND = NormalDist(); rng = np.random.default_rng(161226)
def m2_fires(d):
    m = d.mean(1); h = T * d.std(1, ddof=1) / math.sqrt(10); return (m - h) > 0
# 1. Узоры несовпадения a:b при чистой связи М2 с решённостью: какие ловит М2 (Δ 0,6; шум σ)
print("1. Доля срабатываний М2 на узоре a:b (a сидов решил только X, b — только Y, прочие одинаковы), Δ 0,6, 20 000 повторов шума:")
for sig in (0.0, 0.01, 0.03, 0.06, 0.1):
    row = []
    for a, b in ((3, 0), (4, 1), (5, 1), (5, 2), (6, 1), (6, 2), (7, 1), (8, 2), (7, 2)):
        base = np.array([.6] * a + [-.6] * b + [0.] * (10 - a - b)); d = base[None, :] + rng.normal(0, sig * math.sqrt(2), (20000, 10)) if sig else base[None, :]
        row.append(f"{a}:{b} {m2_fires(d).mean():.2f}")
    print(f"   σ {sig}: " + ", ".join(row))
print("   М1 новое правило на тех же узорах:", ", ".join(f"{a}:{b} {RD.m1_helps(a, b)}" for a, b in ((3, 0), (4, 1), (5, 1), (5, 2), (6, 1), (6, 2), (7, 1), (8, 2), (7, 2))))
# 2. Мощность и уровень одной разности
def sim(q0, q1, rho, delta, sig, dcont=0., n=40000):
    w = rng.normal(size=(n, 10)); zx = math.sqrt(rho) * w + math.sqrt(1 - rho) * rng.normal(size=(n, 10)); zy = math.sqrt(rho) * w + math.sqrt(1 - rho) * rng.normal(size=(n, 10))
    sx = zx < (ND.inv_cdf(q1) if q1 > 0 else -np.inf); sy = zy < (ND.inv_cdf(q0) if q0 > 0 else -np.inf)
    n10 = (sx & ~sy).sum(1); n01 = (sy & ~sx).sum(1)
    d = delta * (sx.astype(float) - sy) + dcont + rng.normal(0, sig * math.sqrt(2), (n, 10))
    new = np.array([RD.m1_helps(int(a), int(b)) for a, b in zip(n10, n01)]); old = (n10 - n01) >= 3; m2 = m2_fires(d)
    return new.mean(), old.mean(), m2.mean(), (new | m2).mean(), (old | m2).mean()
print("\n2. Одна разность X − Y: доля срабатываний (Монте-Карло, 40 000). Столбцы: М1 новое | М1 прежнее | М2 | новое ∪ М2 | прежнее ∪ М2")
for rho in (0., .5):
    for delta, sig in ((.6, .03), (.6, .1), (0., 1.)):
        print(f"  ρ {rho}, Δ {delta}, σ {sig}" + ("   (модель автора: М2 не связана с решённостью)" if delta == 0 else ""))
        for q0, q1 in ((.0, .0), (.2, .2), (.3, .3), (.5, .5), (.0, .3), (.0, .5), (.1, .4), (.2, .5), (.3, .6), (.3, .8), (.4, .7), (.4, .9)):
            r = sim(q0, q1, rho, delta, sig)
            print(f"     q опоры {q0}, q X {q1}: " + " | ".join(f"{x:.3f}" for x in r))
