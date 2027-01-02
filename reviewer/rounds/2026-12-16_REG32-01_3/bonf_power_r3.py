"""REG32-01 р3, проверяющий: README §5 — «Бонферрони на 9 вопросов: порог t 2,262 → 3,622; мощность при 10 сидах упала бы сильно (насколько — не считал)».
Пересчёт: порог — tq из kid/tstat.py; мощность одностороннего парного t (10 сидов) при стандартизованном эффекте d = среднее/ст. откл. разности —
Монте-Карло, 200 000 на точку.
python3 bonf_power_r3.py <корень снимка с kid/>"""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.join(sys.argv[1], "kid"))
from tstat import tq
t1, t9 = tq(.975, 9), tq(1 - .025 / 9, 9)
print(f"порог t (df 9): одна проверка 2,5 % — {t1:.3f}; Бонферрони 2,5 %/9 — {t9:.3f}")
rng = np.random.default_rng(9); n = 10
for d in (.5, .8, 1., 1.2, 1.5):
    x = rng.normal(d, 1, (200000, n)); t = x.mean(1) / (x.std(1, ddof=1) / math.sqrt(n))
    print(f"d {d}: мощность {np.mean(t > t1):.3f} → {np.mean(t > t9):.3f}")
