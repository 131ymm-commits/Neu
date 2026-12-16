"""REG32-01 р3, проверяющий: таблица исходов как она есть (table() снимка d4d2247e) на мирах с эффектом и без.
Вопросы: (а) строка 1 («base, base2 или base3 решает») стоит первой и закрывает остальное — сколько миров с сильной добавкой она
съедает; (б) ложная добавка при условии, что таблица дошла до добавок (строка 1 не сработала): отбор по той же опоре, против которой
считаются разности; (в) «ускоряет» без встречной проверки — ложные кандидаты в мирах строки 1.
Мир — как table_null_mc.py автора (12 ветвей × 10 сидов, латентный сдвиг сида ρ, решён при z < Φ⁻¹(q)), с двумя отличиями по выбору:
  М2 — связанная с решённостью: Δ·решён + шум N(0, σ²) (Δ 0,6, σ 0,05), либо модель автора (Δ 0, σ 1);
  first090 у решённого сида — точка кривой, равномерно 6…19 (шаг 50 000), независимо по ветвям (эффекта скорости нет); у нерешённого — None.
Эффект: ветви из EFF решают с q1 вместо q0 (остальные — q0). Монте-Карло.
python3 table_gate_r3.py <корень снимка с kid/> [N]"""
import math, os, sys
import numpy as np
from statistics import NormalDist
ROOT = sys.argv[1]; sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
from tstat import tq
N = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2] != "0" else 2000
T975 = tq(.975, 9); SEEDS = list(range(90, 100)); ARMS = RD.ARMS; ND = NormalDist(); IX = {a: i for i, a in enumerate(ARMS)}
def world(rng, q0, rho, eff=None, delta=.6, sig=.05):
    eff = eff or {}
    w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
    thr = np.array([ND.inv_cdf(eff.get(a, q0)) if eff.get(a, q0) > 0 else -np.inf for a in ARMS])[:, None]
    sol = z < thr
    m2 = (rng.normal(size=10)[None, :] + rng.normal(size=(12, 10))) if delta == 0 else (delta * sol + rng.normal(0, sig, (12, 10)))
    f0 = rng.integers(6, 20, size=(12, 10)) * 50000
    A = {a: {"solves": int(sol[i].sum()) >= RD.SOLVES, "seeds": SEEDS, "first090": [int(f0[i, j]) if sol[i, j] else None for j in range(10)], "still_growing": 0}
         for i, a in enumerate(ARMS)}
    P = {}
    for x, y in RD.PAIRS:
        d = m2[IX[x]] - m2[IX[y]]; m = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
        P[f"{x}−{y}"] = {"M1_only_first": int((sol[IX[x]] & ~sol[IX[y]]).sum()), "M1_only_second": int((sol[IX[y]] & ~sol[IX[x]]).sum()),
                         "M2": [round(m, 4), round(m - h, 4), round(m + h, 4)]}
    return {"steps": 1000000, "arms": A, "pairs": P}
HEADROWS = ("2о", 2, 3, "2н", 4); STEPROWS = (5, 6, 7, "5н")
if __name__ == "__main__":
    rng = np.random.default_rng(20261216 + 3)
    print(f"N = {N} миров на строку")
    print("(а)–(б) без эффекта. Столбцы: строка 1 | ложная добавка (любая строка о добавке) | ложная добавка, если строка 1 не сработала | "
          "строка 1 и непустой список «ускоряют» (ложные кандидаты в тест)")
    for delta, sig, nm in ((.6, .05, "М2 связана с решённостью"), (0., 1., "модель автора")):
        for rho in (0., .5):
            for q in (.1, .3, .4, .5):
                r1 = fa = fa_n1 = n1 = fst = 0
                for _ in range(N):
                    t = RD.table(world(rng, q, rho, delta=delta, sig=sig)); rows = t["rows"]
                    is1 = rows == [1]; add = any(isinstance(r, tuple) for r in rows) or any(r in STEPROWS for r in rows)
                    r1 += is1; fa += add; n1 += (not is1); fa_n1 += add and not is1; fst += is1 and bool(t["faster"])
                print(f"  {nm}, ρ {rho}, q {q}: {r1/N:.3f} | {fa/N:.3f} | {fa_n1/max(1,n1):.3f} | {fst/N:.3f}")
    print("(в) сильная добавка: reg (λ 0,3) решает с q1, остальные ветви и опоры — с q0; М2 связана с решённостью (Δ 0,6, σ 0,05).")
    print("    Столбцы: строка 1 | reg — кандидат (строка голов при λ 0,3 или задание A в тесте) | reg — кандидат при строке 1 (через «ускоряет») | reg — кандидат без строки 1")
    for rho in (0., .5):
        for q0, q1 in ((.2, .6), (.3, .7), (.3, .8), (.4, .8), (.4, .9)):
            r1 = cand = cand1 = n1 = cand_n = nn = 0
            for _ in range(N):
                t = RD.table(world(rng, q0, rho, eff={"reg": q1})); rows = t["rows"]; is1 = rows == [1]
                c = ("A" in t["jobs"]) or any(isinstance(r, tuple) and r[1] == .3 for r in rows)
                r1 += is1; cand += c
                if is1: n1 += 1; cand1 += c
                else: nn += 1; cand_n += c
            print(f"  ρ {rho}, q0 {q0} → q1 {q1}: {r1/N:.3f} | {cand/N:.3f} | {cand1/max(1,n1):.3f} | {cand_n/max(1,nn):.3f}")
