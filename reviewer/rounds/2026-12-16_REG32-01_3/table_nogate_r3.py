"""REG32-01 р3, проверяющий: то же, что table_gate_r3.py, но строка 1 не закрывает таблицу — мой вариант правки:
опоры получают solves = False перед вызовом table() (строки о добавках считаются во всех мирах), а строка 1 — отдельно, как строка 11.
Сравнение: ложная добавка без отбора по опоре и доля миров, где сильная добавка reg — кандидат.
python3 table_nogate_r3.py <корень снимка с kid/> [N]"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import table_gate_r3 as TG   # только world() и константы: прогон table_gate_r3 под __main__
RD = TG.RD; STEPROWS = TG.STEPROWS
N = 2000; rng = np.random.default_rng(20261216 + 4)
def table_nogate(S):
    r1 = any(S["arms"][b]["solves"] for b in ("base", "base2", "base3"))
    for b in ("base", "base2", "base3"): S["arms"][b] = dict(S["arms"][b], solves=False)
    return r1, RD.table(S)
print(f"N = {N}. Без эффекта, М2 связана с решённостью (Δ 0,6, σ 0,05). Столбцы: строка 1 (отдельно) | ложная добавка во всех мирах")
for rho in (0., .5):
    for q in (.1, .3, .4, .5):
        r1 = fa = 0
        for _ in range(N):
            a, t = table_nogate(TG.world(rng, q, rho)); rows = t["rows"]
            r1 += a; fa += any(isinstance(r, tuple) for r in rows) or any(r in STEPROWS for r in rows)
        print(f"  ρ {rho}, q {q}: {r1/N:.3f} | {fa/N:.3f}")
print("Сильная добавка reg (λ 0,3): q0 → q1. Столбцы: строка 1 (отдельно) | reg — кандидат")
for rho in (0., .5):
    for q0, q1 in ((.2, .6), (.3, .7), (.3, .8), (.4, .8), (.4, .9)):
        r1 = cand = 0
        for _ in range(N):
            a, t = table_nogate(TG.world(rng, q0, rho, eff={"reg": q1})); rows = t["rows"]
            r1 += a; cand += ("A" in t["jobs"]) or any(isinstance(r, tuple) and r[1] == .3 for r in rows)
        print(f"  ρ {rho}, q0 {q0} → q1 {q1}: {r1/N:.3f} | {cand/N:.3f}")
