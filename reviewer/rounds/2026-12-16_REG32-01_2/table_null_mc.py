"""REG32-01 р2, проверяющий: доля ложного «помогает» в таблице исходов README §5 при нуле (ни одна добавка не действует, никто не решает).
«помогает» по М2 = парный 95 % интервал разности целиком выше 0 (df 9). Разности, на которых стоят строки 2–7 и 9:
reg−base, regshuf−base, regb−reg (A); think−base2, endmark−base2, thinkpre−base2 (B); reg1−base3, regshuf1−base3, regb1−reg1 (C).
Шум сида у ветви — независимый N(0, 1) после вычитания общего (парный план убирает общую часть сида)."""
import numpy as np
T975 = 2.2621571627409915
rng = np.random.default_rng(7); S, n = 40000, 10
B = {a: rng.normal(0, 1, (S, n)) for a in ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1")}
def helps(d): m = d.mean(1); h = T975 * d.std(1, ddof=1) / np.sqrt(n); return m - h > 0
P = [("reg", "base"), ("regshuf", "base"), ("regb", "reg"), ("think", "base2"), ("endmark", "base2"), ("thinkpre", "base2"), ("reg1", "base3"), ("regshuf1", "base3"), ("regb1", "reg1")]
H = np.stack([helps(B[x] - B[y]) for x, y in P])
print("доля «помогает» по одной разности:", " ".join(f"{x}−{y} {h.mean():.3f}" for (x, y), h in zip(P, H)))
print("хотя бы одно «помогает» из 9 (строки 2–9 вместо 10):", round(float(H.any(0).mean()), 3))
print("по заданиям: A", round(float(H[:3].any(0).mean()), 3), " B", round(float(H[3:6].any(0).mean()), 3), " C", round(float(H[6:].any(0).mean()), 3))
