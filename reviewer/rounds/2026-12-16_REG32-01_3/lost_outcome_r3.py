"""REG32-01 р3, проверяющий: исход «добавка решает ≥ 5 из 10, опора 3–4 из 10» — куда его кладёт table() снимка d4d2247e.
Мир — table_gate_r3.world (М2 связана с решённостью, Δ 0,6, σ 0,05; first090 без эффекта скорости). reg решает с q1, прочие — с q0.
Отбор миров: reg решил ≥ 5 сидов, base — 3 или 4 (по самой сводке: M1 reg и base из пар). N миров до отбора — 20 000 на строку.
python3 lost_outcome_r3.py <корень снимка>"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import table_gate_r3 as TG
RD = TG.RD; rng = np.random.default_rng(20261216 + 31)
for rho in (0., .5):
    for q0, q1 in ((.3, .6), (.35, .65), (.35, .75)):
        n = r1 = r10 = cand = other = 0
        for _ in range(20000):
            S = TG.world(rng, q0, rho, eff={"reg": q1}); p = S["pairs"]["reg−base"]
            # решённые у reg и base: только reg + общие = M1 reg; восстановим из first090 (у решённого сида — не None)
            nr = sum(f is not None for f in S["arms"]["reg"]["first090"]); nb = sum(f is not None for f in S["arms"]["base"]["first090"])
            if not (nr >= 5 and nb in (3, 4)): continue
            n += 1; t = RD.table(S); rows = t["rows"]
            c = ("A" in t["jobs"]) or any(isinstance(r, tuple) and r[1] == .3 for r in rows)
            if rows == [1]: r1 += 1
            elif rows in (["10п"], ["10о"]): r10 += 1
            if c: cand += 1
        print(f"ρ {rho}, q0 {q0} → q1 {q1}: миров с reg ≥ 5 и base 3–4 — {n}; строка 1 — {r1/n:.3f}; строка 10 («потолок» или обрыв) — {r10/n:.3f}; reg — кандидат (строка голов λ 0,3 или задание A) — {cand/n:.3f}")
