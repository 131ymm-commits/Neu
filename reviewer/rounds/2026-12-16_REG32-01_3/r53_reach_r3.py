"""REG32-01 р3, проверяющий: достижим ли случай «regshuf − base и reg − regshuf помогают, reg − base — нет» (k, c, ¬h), где table() даёт
строку 3, а README §5 — ни одной строки голов. Миры: (1) М2 связана с решённостью (Δ 0,6) — мои миры table_gate_r3.world;
(2) модель автора (М2 не зависит от решённости) — без эффекта и с эффектами regshuf и reg. 20 000 миров на строку.
python3 r53_reach_r3.py <корень снимка>"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import table_gate_r3 as TG
RD = TG.RD; rng = np.random.default_rng(53)
def kch(S):
    return RD.helps(S, "regshuf", "base"), RD.helps(S, "reg", "regshuf"), RD.helps(S, "reg", "base")
for nm, delta, sig in (("М2 связана с решённостью", .6, .05), ("модель автора", 0., 1.)):
    for q0, eff in ((.0, {}), (.3, {}), (.1, {"regshuf": .4}), (.1, {"regshuf": .4, "reg": .4}), (.3, {"regshuf": .6, "reg": .3})):
        n = 0
        for _ in range(20000):
            k, c, h = kch(TG.world(rng, q0, .5, eff=eff, delta=delta, sig=sig)); n += k and c and not h
        print(f"{nm}, q0 {q0}, эффект {eff}: (k, c, ¬h) в {n} из 20000")
