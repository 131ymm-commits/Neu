"""REG32-01 р2, проверяющий: общий ложный уровень «помогает» таблицы исходов (README §5) при нулевом эффекте у всех ветвей,
когда часть сидов решает. «помогает» X против Y = (решённых у X больше хотя бы на 3) или (парный 95 % интервал М2 целиком выше 0).
Монте-Карло (оценка, не перебор): 12 ветвей × 10 сидов; сид решается с вероятностью q независимо у каждой ветви (ρ = 0:
по точному счёту m1_null_exact.txt связь ветвей сида только снижает ложный уровень М1); М2 = шум сида N(0, 1) независимо.
Разности — 9 из строк 2–9: reg−base, regshuf−base, regb−reg, think−base2, endmark−base2, thinkpre−base2, reg1−base3,
regshuf1−base3, regb1−reg1. Печатает долю «помогает» по одной разности и долю «хотя бы одно из 9»."""
import numpy as np
T975 = 2.2621571627409915
ARMS = ["base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1"]
PAIRS = [("reg", "base"), ("regshuf", "base"), ("regb", "reg"), ("think", "base2"), ("endmark", "base2"), ("thinkpre", "base2"),
         ("reg1", "base3"), ("regshuf1", "base3"), ("regb1", "reg1")]
rng = np.random.default_rng(31); S, n = 40000, 10
print("q | по одной разности (среднее по 9) | хотя бы одно из 9")
for q in (0.0, 0.1, 0.3, 0.5):
    sol = {a: rng.random((S, n)) < q for a in ARMS}; m2 = {a: rng.normal(0, 1, (S, n)) for a in ARMS}
    hits = []
    for x, y in PAIRS:
        d1 = sol[x].sum(1) - sol[y].sum(1); d = m2[x] - m2[y]
        ci = d.mean(1) - T975 * d.std(1, ddof=1) / np.sqrt(n) > 0
        hits.append((d1 >= 3) | ci)
    H = np.array(hits)
    print(f"{q} | {H.mean():.3f} | {H.any(0).mean():.3f}")
