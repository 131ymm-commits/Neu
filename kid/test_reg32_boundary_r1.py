"""REG32-01 р1, проверяющий (копия из reviewer/rounds/2026-12-16_REG32-01_1, путь к корню — от kid/): граница «растёт в конце» (README §3: обрыв, если прирост ≥ 0,02) на точных долях k/1000.
python3 test_boundary_r1.py [<корень с kid/>] — на исходном коде падает (находка 10), после patch_reg32_read_eps.diff проходит.
Зовёт summary() целиком: жизнь с приростом ровно 20/1000 между точками 750 000 и 1 000 000 шагов должна считаться растущей."""
import os, sys
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
acc = lambda k: float(np.mean(np.arange(1000) < k))   # как reg32.acc: доля из 1000
LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13)
def life(k):
    c = [{"step": s, "acc5": .5, "acc7": acc(k), "acc10": .3} for s in range(50000, 1000001, 50000)]; c[-1]["acc7"] = acc(k + 20)
    return {"arm": "base", "seed": 90, "steps": 1000000, "lam": 0., "final": {f"acc{L}": .5 for L in LENS}, "guess": {f"guess{L}": .1 for L in LENS},
            "curve": c, "probe": {**{f"a{j}": {"acc": .5, "major": .1} for j in range(7)}, "bmod7": {"acc": .15, "major": .15}},
            "data_hash": 1, "init_hash": 1., "seconds": 1.}
bad = [k for k in range(0, 981) if RD.summary({("base", 90): life(k)})["arms"]["base"]["still_growing"] != 1]
print(f"прирост ровно 20/1000 (k → k + 20 из 1000): «не растёт» у {len(bad)} из 981 пар; первые k: {bad[:5]}")
print("ИТОГ: всё прошло" if not bad else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if not bad else 1)
