"""REG32-01 р4, проверяющий: как читать раздел 3 README §5 («ложная добавка при М1 base»).
Мир — дословная копия world() из experiments/2026-12-16_REG32-01/table_null/table_null_mc.py (редакция ea093902): 12 ветвей × 10 сидов,
q, ρ, М2 «автора» или «связанная», first090 у решённых равномерно 6…19 точек. table() — из kid/reg32_read.py (снимок f9b1f8b7).
Считаю:
 (а) ложную добавку по заданиям: A — строки голов λ 0,3 (2о, 2, 3н, 3, 2н, 4 при 0,3); B — 5, 6, 7, 5н; C — строки голов λ 1;
     условно по М1 своей опоры (base, base2, base3) и по М1 base (как в README);
 (б) «любая ложная добавка» условно по М1 base и условно по наименьшей из трёх опор;
 (в) как часто срабатывает буква README «интервалы reg − regshuf и reg1 − regshuf1 по разные стороны 0 — обе λ», когда головы a сработали
     только при одной λ (код тогда даёт одну λ).
python3 reading_r4.py [N] → reading_r4.txt (печать)"""
import math, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "_tmp", "src", "kid"))
import reg32_read as RD
from tstat import tq
from statistics import NormalDist
N = int(sys.argv[1]) if len(sys.argv) > 1 else 6000
T975 = tq(.975, 9); SEEDS = list(range(90, 100)); ARMS = RD.ARMS; ND = NormalDist(); GAP = 1000000 // 20
def thr(q): return -np.inf if q <= 0 else np.inf if q >= 1 else ND.inv_cdf(q)
def world(rng, q, rho, linked, qx=None):  # копия table_null_mc.world (ea093902)
    w = rng.normal(size=10); z = math.sqrt(rho) * w[None, :] + math.sqrt(1 - rho) * rng.normal(size=(12, 10))
    qs = np.array([qx if (qx is not None and a == "reg") else q for a in ARMS]); sol = z < np.array([thr(v) for v in qs])[:, None]
    m2 = (.6 * sol + .05 * rng.normal(size=(12, 10))) if linked else (rng.normal(size=10)[None, :] + rng.normal(size=(12, 10)))
    f090 = rng.integers(6, 20, size=(12, 10)) * GAP
    A = {a: {"solves": int(sol[i].sum()) >= RD.SOLVES, "M1_solved": int(sol[i].sum()), "n": 10, "seeds": SEEDS, "still_growing": 0,
             "first090": [int(f090[i, j]) if sol[i, j] else None for j in range(10)]} for i, a in enumerate(ARMS)}
    ix = {a: i for i, a in enumerate(ARMS)}; P = {}
    for x, y in RD.PAIRS:
        d = m2[ix[x]] - m2[ix[y]]; m = float(d.mean()); h = T975 * float(d.std(ddof=1)) / math.sqrt(10)
        P[f"{x}−{y}"] = {"M1_only_first": int((sol[ix[x]] & ~sol[ix[y]]).sum()), "M1_only_second": int((sol[ix[y]] & ~sol[ix[x]]).sum()), "M2": [m, m - h, m + h]}
    return {"steps": 1000000, "arms": A, "pairs": P}
def bin_(b): return "0" if b == 0 else "1–2" if b <= 2 else "3–4" if b <= 4 else "≥ 5"
BINS = ("0", "1–2", "3–4", "≥ 5")
rng = np.random.default_rng(4161216)
print(f"N = {N} миров на строку; уровень «кандидат»")
print("(а) ложная добавка по заданиям, условно по М1 своей опоры | условно по М1 base (как README); ячейка — доля (число миров)")
for linked in (False, True):
    for rho in (0., .5):
        for q in (.3, .5):
            cnt = {j: {"own": {b: [0, 0] for b in BINS}, "base": {b: [0, 0] for b in BINS}} for j in "ABC"}
            anyb = {b: [0, 0] for b in BINS}; anymin = {b: [0, 0] for b in BINS}; split1 = 0; one_l = 0
            for _ in range(N):
                S = world(rng, q, rho, linked); t = RD.table(S); A = S["arms"]
                fa = any(isinstance(r, tuple) and r[1] == .3 for r in t["rows"]); fc = any(isinstance(r, tuple) and r[1] == 1. for r in t["rows"])
                fb = any(r in (5, 6, 7, "5н") for r in t["rows"])
                for j, f, opp in (("A", fa, "base"), ("B", fb, "base2"), ("C", fc, "base3")):
                    bo = bin_(A[opp]["M1_solved"]); bb = bin_(A["base"]["M1_solved"])
                    cnt[j]["own"][bo][0] += f; cnt[j]["own"][bo][1] += 1; cnt[j]["base"][bb][0] += f; cnt[j]["base"][bb][1] += 1
                fany = fa or fb or fc; bb = bin_(A["base"]["M1_solved"]); bm = bin_(min(A[b]["M1_solved"] for b in RD.BASES))
                anyb[bb][0] += fany; anyb[bb][1] += 1; anymin[bm][0] += fany; anymin[bm][1] += 1
                ga = [lam for lam, _ in RD.LAMS if any(isinstance(r, tuple) and r[1] == lam and r[0] != 4 for r in t["rows"])]
                if len(ga) == 1:
                    one_l += 1; qa, qc = S["pairs"]["reg−regshuf"]["M2"], S["pairs"]["reg1−regshuf1"]["M2"]
                    split1 += (qa[1] > 0 and qc[2] < 0) or (qa[2] < 0 and qc[1] > 0)
            f = lambda d: " / ".join(f"{v[0] / v[1]:.3f} ({v[1]})" if v[1] else "— (0)" for v in d.values())
            print(f"М2 {'связанная' if linked else 'автора'}, ρ {rho}, q {q}:")
            for j in "ABC": print(f"   задание {j}: по своей опоре {f(cnt[j]['own'])} | по base {f(cnt[j]['base'])}")
            print(f"   любая: по М1 base {f(anyb)} | по наименьшей из трёх опор {f(anymin)}")
            print(f"   (в) головы a только при одной λ: {one_l} миров; из них интервалы reg − regshuf и reg1 − regshuf1 по разные стороны 0: {split1}")
