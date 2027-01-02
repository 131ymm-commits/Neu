"""REG32-01 р1, проверяющий (копия из reviewer/rounds/2026-12-16_REG32-01_1, путь к корню — от kid/): патч самопроверки kid/reg32_read.py — мир настоящей формы (7 ветвей × 10 сидов, кривые из 20 точек
по 50 000 шагов, угадывание разное по длинам, как в json сухого прогона), чтение папок и main().
python3 test_reg32_read_r1.py [<корень с kid/>]
Ожидаемые числа — независимый пересчёт и литералы README §3 (М1 ≥ 0,9 на длине 7; М2 — 4–7; М3 — длина 10; рост ≥ 0,02 за последние 25 %)."""
import json, math, os, subprocess, sys, tempfile
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
from tstat import paired_t
ok = []
def chk(name, cond): ok.append((name, bool(cond)))

ARMS7 = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre"); HEADS = {"reg": "a", "regshuf": "a", "regb": "ab"}
LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13)
GUESS = {1: .905, 2: .5, 3: .3, 4: .2, 5: .15, 6: .13, 7: .118, 10: .115, 13: .112}   # форма json сухого прогона: угадывание падает с длиной
STEPS = 1000000
def acc_k(k): return float(np.mean(np.arange(1000) < k))   # точность как в reg32.acc: доля из 1000 (float64)

def life(arm, seed, rng, acc7, tail=0.04):
    f = {f"acc{L}": acc_k(int(rng.integers(300, 990))) for L in LENS}; f["acc7"] = acc_k(int(round(acc7 * 1000)))
    f["acc10"] = acc_k(int(rng.integers(100, 400))); f["acc13"] = acc_k(int(rng.integers(50, 100)))
    end = int(round(acc7 * 1000)); ref = end - int(round(tail * 1000))
    curve = [{"step": s, "acc5": .5, "acc7": acc_k(ref - (15 - i)) if i < 15 else (acc_k(ref) if i == 15 else acc_k(end - (19 - i))), "acc10": .3}
             for i, s in enumerate(range(50000, STEPS + 1, 50000))]
    curve[14]["acc7"] = acc_k(ref)  # точка 750 000 — отсчёт хвоста
    curve[-1]["acc7"] = f["acc7"]
    r = {"arm": arm, "seed": seed, "steps": STEPS, "lam": .3 if arm in HEADS else 0., "final": f, "guess": {f"guess{L}": GUESS[L] for L in LENS},
         "curve": curve, "probe": {**{f"a{k}": {"acc": round(float(rng.uniform(.3, 1)), 4), "major": .11} for k in range(7)}, "bmod7": {"acc": round(float(rng.uniform(.14, .9)), 4), "major": .15}},
         "data_hash": 1000 + seed, "init_hash": 7. * seed, "seconds": float(rng.uniform(4000, 6000))}
    if arm in HEADS: r["heads"] = {**{f"a{k}": round(float(rng.uniform(.2, 1)), 3) for k in range(7)}, **({"bmod7": round(float(rng.uniform(.1, .9)), 3)} if "b" in HEADS[arm] else {})}
    return r

rng = np.random.default_rng(11); R = {}
ACC7 = {"base": [.3, .31, .85, .2, .95, .3, .4, .5, .29, .33], "reg": [.95, .9, .5, .97, .6, .92, .3, .99, .85, .91]}
for arm in ARMS7:
    for i, s in enumerate(range(90, 100)):
        a7 = ACC7.get(arm, [.3 + .02 * i] * 10)[i] if arm in ACC7 else .3 + .02 * i
        R[(arm, s)] = life(arm, s, rng, a7, tail=(.03 if i % 2 == 0 else .01))
S = RD.summary(R)

# 1. М1: порог 0,9 на длине 7 (0,85 — не решён)
chk("1 М1: base — 1 решён (0,95), reg — 6 (0,95 0,9 0,97 0,92 0,99 0,91; 0,85 — нет)", S["arms"]["base"]["M1_solved"] == 1 and S["arms"]["reg"]["M1_solved"] == 6)
# 2. М2, М3 — независимый пересчёт с угадыванием своей длины
def m2(r): return np.mean([r["final"][f"acc{L}"] - GUESS[L] for L in (4, 5, 6, 7)])
def m3(r): return r["final"]["acc10"] - GUESS[10]
for arm in ("base", "reg", "think"):
    rs = [R[(arm, s)] for s in range(90, 100)]
    chk(f"2 {arm}: М2 = среднее по 4–7 (точность − угадывание своей длины), М3 = длина 10 − угадывание 10; среднее, ст. откл. ddof 1",
        abs(S["arms"][arm]["M2_mean"] - round(float(np.mean([m2(r) for r in rs])), 4)) < 1e-12 and abs(S["arms"][arm]["M3_mean"] - round(float(np.mean([m3(r) for r in rs])), 4)) < 1e-12
        and abs(S["arms"][arm]["M2_sd"] - round(float(np.std([m2(r) for r in rs], ddof=1)), 4)) < 1e-12 and S["arms"][arm]["guess7"] == .118)
# 3. хвост: рост ≥ 0,02 за последние 25 % — сиды с хвостом 0,03 растут, с 0,01 — нет (5 и 5)
chk("3 растут в конце: 5 из 10 (хвост 0,03 у чётных, 0,01 у нечётных)", all(S["arms"][a]["still_growing"] == 5 for a in ARMS7))
Rb = {k: dict(v) for k, v in R.items()}; c = [dict(x) for x in R[("base", 91)]["curve"]]; c[14]["acc7"] = acc_k(1); c[-1]["acc7"] = acc_k(21)   # 0,021 − 0,001 = 0,02 во float ровно
assert c[-1]["acc7"] - c[14]["acc7"] == .02
Rb[("base", 91)] = dict(R[("base", 91)], curve=c); Sb = RD.summary(Rb)   # сид 91 (хвост был 0,01) становится растущим
chk("3б рост ровно 0,02 (во float — ровно 0,02) — «растёт» (README: обрыв, если ≥ 0,02)", Sb["arms"]["base"]["still_growing"] == 6)
# 4. пробник и головы — средние по всем сидам, acc (не major); время — наибольшее
chk("4 пробник: среднее acc по сидам", all(abs(S["arms"]["base"]["probe_mean"][k] - round(float(np.mean([R[("base", s)]["probe"][k]["acc"] for s in range(90, 100)])), 4)) < 1e-12 for k in S["arms"]["base"]["probe_mean"]))
chk("4б головы: среднее по сидам; regb — с bmod7", all(abs(S["arms"]["regb"]["heads_mean"][k] - round(float(np.mean([R[("regb", s)]["heads"][k] for s in range(90, 100)])), 4)) < 1e-12 for k in S["arms"]["regb"]["heads_mean"])
     and "bmod7" in S["arms"]["regb"]["heads_mean"] and "bmod7" not in S["arms"]["reg"]["heads_mean"])
chk("4в время — наибольшее по сидам", S["arms"]["base"]["seconds_max"] == max(R[("base", s)]["seconds"] for s in range(90, 100)))
# 5. пары: все пары README §3 и regshuf − base; знак М2 и М3 — «первый минус второй»
need = {"reg−base", "reg−regshuf", "regb−reg", "regb−base", "think−base2", "think−thinkpre", "thinkpre−base2", "base2−base", "regshuf−base"}
chk("5 пары: все пары README §3 и regshuf − base", need <= set(S["pairs"]))
for x, y in (("reg", "base"), ("think", "thinkpre")):
    p = S["pairs"][f"{x}−{y}"]
    chk(f"5б {x} − {y}: М2 и М3 — парный t разностей «первый − второй»", p["M2"] == paired_t([m2(R[(x, s)]) - m2(R[(y, s)]) for s in range(90, 100)])
        and p["M3"] == paired_t([m3(R[(x, s)]) - m3(R[(y, s)]) for s in range(90, 100)]))
# 6. парный план: расхождение одного init_hash останавливает сводку
Ri = dict(R); Ri[("reg", 93)] = dict(R[("reg", 93)], init_hash=-1.)
try: RD.summary(Ri); chk("6 парный план: другой init_hash останавливает сводку", False)
except AssertionError: chk("6 парный план: другой init_hash останавливает сводку", True)
# 7. доля решённых — от числа сидов ветви (9 сидов)
R9 = {k: v for k, v in R.items() if k != ("reg", 99)}; S9 = RD.summary(R9)
chk("7 доля решённых при 9 сидах = 5/9 (сид 99 reg решён — убран)", S9["arms"]["reg"]["M1_share"] == round(5 / 9, 4) and S9["arms"]["reg"]["n"] == 9)
# 8. чтение папок как в задании сводки (gha_out/reg32_pNN/runs, gha_out/reg32_qNN/runs) и main()
tmp = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); dirs = []
for s in range(90, 100):
    for j, arms in (("p", ("base", "reg", "regshuf", "regb")), ("q", ("base2", "think", "thinkpre"))):
        d = os.path.join(tmp, f"reg32_{j}{s}", "runs"); os.makedirs(d, exist_ok=True); dirs.append(d)
        for a in arms: json.dump(R[(a, s)], open(os.path.join(d, f"{a}_s{s}.json"), "w"))
L8 = RD.load(dirs)
chk("8 load: все 70 жизней, base2 тоже", len(L8) == 70 and sum(1 for k in L8 if k[0] == "base2") == 10)
chk("8б load ищет и во вложенных папках (папка задания вместо runs/)", len(RD.load([os.path.dirname(d) for d in dirs])) == 70)
dup = os.path.join(tmp, "dup"); os.makedirs(dup); json.dump(R[("base", 90)], open(os.path.join(dup, "x.json"), "w"))
try: RD.load(dirs + [dup]); chk("8в повтор жизни (ветвь, сид) останавливает чтение", False)
except AssertionError: chk("8в повтор жизни (ветвь, сид) останавливает чтение", True)
oj = os.path.join(tmp, "sum.json")
pr = subprocess.run([sys.executable, os.path.join(ROOT, "kid", "reg32_read.py"), oj] + dirs, capture_output=True, text=True, timeout=60)
SM = json.load(open(oj)) if os.path.exists(oj) else {}
chk("8г main: все 20 папок прочитаны (по 10 сидов у каждой из 7 ветвей)", pr.returncode == 0 and SM and all(SM["arms"][a]["n"] == 10 for a in ARMS7))

# 9. текст сводки (pilot_sum.txt читает автор): М3 пары — своё число; «решено k из n» — по числу сидов ветви
T9 = RD.show(S9); p = S9["pairs"]["reg−base"]
chk("9 текст: строка пары reg − base печатает М3 пары", f"М3 {p['M3']}" in T9 and f"М2 {p['M2']}" in T9)
chk("9б текст: «решено … из 9» у ветви с 9 сидами", f"{S9['arms']['reg']['M1_solved']} из 9" in T9)

for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
