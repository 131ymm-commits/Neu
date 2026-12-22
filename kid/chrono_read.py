"""Волна chrono (KIDLAB-01; поиск апгрейдов 15.12, № 36): ветви g7_msb_df (база, перезапуск), g7_msb_df_chrono и g7_msb_df_chronoc (контроль)
на уроках матриц (KID_TASKS=matmul), сиды 90–99, 800 дней; три ветви одного сида — в одном задании, на одной машине. Ожидания и план разбора —
docs/2026-12-15_kid_chrono.md (до прогона).
python3 kid/chrono_read.py ПАПКА_ЗАДАНИЯ... [--json out.json] [--pilot ПАПКИ_ПИЛОТА_MATMUL-2...]   (в папке задания — base, chrono, chronoc;
--pilot — последним: всё после него — папки пилота)
python3 kid/chrono_read.py --selftest
Меры по сиду (итог дня 800, summary_s*.json):
- точность каждой из 5 задач матриц (24 — строка на столбец, 25–28 — клетки 2×2) на числах ровно 4, 5, 6 и 7 цифр (final.mm_len, средняя по 4 длинам);
- r4 — среднее по четырём задачам без двух горбов в пилоте MATMUL-2 (24, 25, 26, 27); клетка [1][1] (28) — два горба: в пилоте 0,665–0,689
  или 0,99–1,0, у ms60 0,667–0,69 или 0,899–1,0; поэтому она — доля решённых (≥ 0,9, правило MATMUL-2) и доля в верхнем горбе (> 0,8, середина
  зазора), описательно; new — среднее по всем пяти, описательно; r4_10 и r4_13 — r4 на 10 и 13 цифрах (вне длины обучения), описательно;
- «прежние, 10 цифр» — средняя точность прежних 24 задач на 10 цифрах (final.ood10_per[0:24]);
- незнание и самообман — final.ign, final.self (как в kid/lab.py), описательно.
Сравнения — парный t по сидам (kid/tstat.py: ddof 1, t₀,₉₇₅ с df 9, 4 знака). Исход ожидания: 1 — весь интервал строго на предсказанной стороне
порога, 0 — весь на другой (верхний край не выше порога), None — накрывает порог.
Ch0 (с --pilot): перезапуск базы против пилота MATMUL-2 по r4 — 1, если интервал накрывает 0 (повтор по существу), иначе 0; рядом — число сидов,
у которых итог совпал бит в бит по полям итога пилота (у нынешнего кода есть ещё mm_struct — замер добавлен после пилота).
Замок (все исходы Ch1–Ch5 None): не у всех трёх ветвей все сиды 90–99, день не 800, ветвь не та (chrono, chrono_const), малыш не тот
(весь cfg ветви без ключей chrono не равен CFG_REG — 17 ключей cfg пилота MATMUL-2; причина называет несовпавшие ключи), или один сид
в двух файлах. Ch0 — None, если у пилота или базы не все сиды, сид в двух файлах, день не 800 или cfg не равен CFG_REG.
Решение — по интервалу, округлённому tstat до 4 знаков: при верхнем крае в (0; 5·10⁻⁵) выходит 0, а не None (находка 18; записано в плане)."""
import contextlib, glob, io, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = {"base": "g7_msb_df", "chrono": "g7_msb_df_chrono", "chronoc": "g7_msb_df_chronoc"}
SEEDS = list(range(90, 100)); DAYS = 800; LENS = (4, 5, 6, 7); SOLVED = .9
HUMP = .8  # круглое число в пустом зазоре между горбами [1][1] в пилоте и ms60 (0,69; 0,899; середина — 0,7945) — находки 8 и B2-3
KID = {"cell": "gru", "H": 90, "train_len": 7, "order": "msb", "dreamfresh": 1}  # малыш всех трёх ветвей (g7_msb_df) — находка 9
CFG_REG = {"curio": 1, "pain": 1, "mood": 1, "decay": 1, "sleep": 1, "dream": "good", "ewc": 20.0, "lr": 0.001, "noise": 0.0, "wd": 0.0,
           "focal": 0.0, "curio_mode": "ign", **KID}  # весь cfg базы (17 ключей) = {**FULL, **CFG["g7_msb_df"]} kid/lab.py = cfg пилота MATMUL-2 — находка B2-1
CHRONO = ("chrono", "chrono_const")
NEW = {"dot": "24", "c00": "25", "c01": "26", "c10": "27", "c11": "28"}
R4 = ("dot", "c00", "c01", "c10")
KEYS = list(NEW) + ["r4", "new", "old10", "ign", "self", "r4_10", "r4_13"]
PAIRS = (("chrono", "base"), ("chronoc", "base"), ("chrono", "chronoc"))


def load(dirs, sub=True):
    """sub=True: в каждой папке подпапки base, chrono, chronoc; иначе папки — одна ветвь (пилот). Повтор сида — в «_dup»."""
    R = {a: {} for a in ARMS} if sub else {"pilot": {}}
    for d in dirs:
        for a in R:
            for p in sorted(glob.glob(os.path.join(d, a, "summary_s*.json") if sub else os.path.join(d, "summary_s*.json"))):
                s = json.load(open(p))
                if s["seed"] in R[a]: R[a].setdefault("_dup", []).append((a, s["seed"])); continue
                R[a][s["seed"]] = s
    return R


def meas(s):
    f = s["final"]; m = {k: float(np.mean([f["mm_len"][t][str(L)] for L in LENS])) for k, t in NEW.items()}
    m["r4"] = float(np.mean([m[k] for k in R4])); m["new"] = float(np.mean([m[k] for k in NEW]))
    m["old10"] = float(np.mean(f["ood10_per"][:24])); m["ign"] = float(f["ign"]); m["self"] = float(f["self"])
    for L in ("10", "13"): m["r4_" + L] = float(np.mean([f["mm_len"][NEW[k]][L] for k in R4]))  # вне длины обучения — описательно
    return m


def decide(ci, rel, thr=0.):
    if ci is None or any(x != x for x in ci): return None
    lo, hi = ci[1], ci[2]
    if rel == ">": return 1 if lo > thr else 0 if hi <= thr else None
    return None


def locks(R):
    why = []
    for a, name in ARMS.items():
        if R[a].get("_dup"): why.append(f"{a}: один сид в двух файлах {R[a]['_dup']}")
        miss = [s for s in SEEDS if s not in R[a]]
        if miss: why.append(f"{a}: нет сидов {miss}")
        for s in SEEDS:
            if s in R[a] and (R[a][s]["days"] != DAYS or R[a][s]["cfg"].get("chrono") != (None if a == "base" else 10)
                              or bool(R[a][s]["cfg"].get("chrono_const")) != (a == "chronoc")):
                why.append(f"{a}, сид {s}: день {R[a][s]['days']} или ветвь не та ({R[a][s]['cfg'].get('chrono')}, {R[a][s]['cfg'].get('chrono_const')})")
        for s in SEEDS:
            if s in R[a] and cfg_off(R[a][s]["cfg"]):
                why.append(f"{a}, сид {s}: малыш не тот — cfg не как в регистрации по ключам {cfg_off(R[a][s]['cfg'])}")
    return why


def cfg_off(cf):
    """Ключи cfg без ключей chrono, где он расходится с CFG_REG: другое значение, лишний или пропавший ключ (находки B2-1 и B2-2;
    заменяет прежние замок по KID, maxstage_new и сверку ветвей сида между собой)."""
    return sorted(k for k in set(cf) | set(CFG_REG) if k not in CHRONO and (k not in cf or k not in CFG_REG or cf[k] != CFG_REG[k]))


def diffs(R, x, y, key):
    return paired_t([meas(R[x][s])[key] - meas(R[y][s])[key] for s in SEEDS])


def analyse(R):
    why = locks(R); out = {"замок": why}
    if why: return {**out, "исходы": {k: None for k in ("Ch1", "Ch2", "Ch3", "Ch4", "Ch5")}}
    out["средние"] = {a: {k: round(float(np.mean([meas(R[a][s])[k] for s in SEEDS])), 4) for k in KEYS} for a in ARMS}
    out["c11 решена (≥ 0,9 на длинах 4–7), сидов из 10"] = {a: int(sum(meas(R[a][s])["c11"] >= SOLVED for s in SEEDS)) for a in ARMS}
    out["c11 в верхнем горбе (> 0,8 на длинах 4–7), сидов из 10"] = {a: int(sum(meas(R[a][s])["c11"] > HUMP for s in SEEDS)) for a in ARMS}
    out["сравнения"] = {f"{x} − {y}": {k: diffs(R, x, y, k) for k in KEYS} for x, y in PAIRS}
    c = out["сравнения"]
    out["исходы"] = {"Ch1": decide(c["chrono − base"]["r4"], ">"), "Ch2": decide(c["chrono − chronoc"]["r4"], ">"),
                     "Ch3": decide(c["chrono − base"]["old10"], ">", -.02), "Ch4": decide(c["chrono − base"]["c00"], ">"),
                     "Ch5": decide(c["chronoc − base"]["r4"], ">")}
    return out


def vs_pilot(R, P):
    """Ch0: база этой волны против пилота MATMUL-2 (тот же код ветви; машины могут быть разными — ERRORS № 406)."""
    if R["base"].get("_dup"): return {"Ch0": None, "почему": "сид базы в двух файлах"}
    if not all(s in P for s in SEEDS) or not all(s in R["base"] for s in SEEDS) or P.get("_dup"): return {"Ch0": None, "почему": "не все сиды"}
    off = [(w, s) for s in SEEDS for w, x in (("пилот", P[s]), ("база", R["base"][s])) if x["days"] != DAYS or x["cfg"] != CFG_REG]
    if off: return {"Ch0": None, "почему": f"день или cfg не как в регистрации: {off}"}
    same = sum(all(R["base"][s]["final"].get(k) == v for k, v in P[s]["final"].items()) for s in SEEDS)
    ci = paired_t([meas(R["base"][s])["r4"] - meas(P[s])["r4"] for s in SEEDS])
    return {"сидов бит в бит (поля итога пилота)": int(same), "r4: база − пилот": ci, "Ch0": 1 if ci[1] <= 0 <= ci[2] else 0}


def main(argv):
    opts = {}
    pilot = []
    if "--pilot" in argv: i = argv.index("--pilot"); pilot = argv[i + 1:]; argv = argv[:i]
    if "--json" in argv: i = argv.index("--json"); opts["json"] = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    R = load(argv); A = analyse(R)
    if pilot: A["база против пилота MATMUL-2"] = vs_pilot(R, load(pilot, sub=False)["pilot"])
    for k, v in A.items(): print(k, json.dumps(v, ensure_ascii=False))
    if "json" in opts: json.dump(A, open(opts["json"], "w"), ensure_ascii=False, indent=1)
    return A


def selftest():
    """Два мира на заглушке; у всех ветвей сида общий шум e (разности точные); сиды 90–99 заданы здесь числами, а не через SEEDS.
    Мир 1: у chrono задачи 24, 26, 27 выше базы на 0,1, клетка [0][0] — на 0,15, [1][1] — ниже на 0,6, прежние — на 0,015 ниже; chronoc —
    база плюс свой шум ±0,005. Ждём Ch1 1 (r4: 0,1125; по new было бы −0,03), Ch2 1, Ch3 1, Ch4 1, Ch5 None или 0.
    Мир 2: у chrono 24, 26, 27 выше на 0,1, [0][0] — как у базы, [1][1] = 0,93 у сидов 90–92 и ровно 0,9 у сида 93 (решена — с порогом
    включительно), прежние ниже на 0,025; у chronoc все четыре задачи r4 выше на 0,1. Ждём Ch1 1 (r4: 0,075), Ch2 0 (−0,025), Ch3 0, Ch4 0,
    Ch5 1; [1][1] решена: chrono 4, база 0, chronoc 0. Затем замки, Ch0 и main с --json и --pilot."""
    import tempfile, shutil
    r = np.random.default_rng(3); tmp = tempfile.mkdtemp(); good = True; S10 = list(range(90, 100))
    def chk(c, msg):
        nonlocal good; good &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + msg)
    def summ(a, s, v, old, l4):
        """v — точность по задачам (ключи NEW) на всех длинах; у [1][1] на длине 4 — ещё l4, на длине 3 — 0,99 (длины вне 4–7 в меру
        не входят). Прежние 24 на 10 цифрах — old ± 0,01 по кругу (среднее — old), новые 5 — 0,1."""
        mm = {t: {str(L): v[k] - (.1 if L == 10 else .2 if L == 13 else 0.) for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)} for k, t in NEW.items()}
        mm[NEW["c11"]]["4"] = v["c11"] + l4; mm[NEW["c11"]]["3"] = .99
        cfg = {"curio": 1, "pain": 1, "mood": 1, "decay": 1, "sleep": 1, "dream": "good", "ewc": 20.0, "H": 90, "lr": 0.001, "cell": "gru",
               "noise": 0.0, "wd": 0.0, "focal": 0.0, "curio_mode": "ign", "train_len": 7, "order": "msb", "dreamfresh": 1,
               **({} if a == "base" else {"chrono": 10}), **({"chrono_const": 1} if a == "chronoc" else {})}  # как cfg в summary lab.py
        return {"cfg": cfg, "seed": s, "days": 800, "final": {"mm_len": mm, "ood10_per": [old + .01 * (i % 3 - 1) for i in range(24)] + [.1] * 5,
                                                               "ign": .05, "self": .01, "mm_struct": {"z": .5}}}
    def world(name, arms, l4):
        for s in S10:
            e = r.normal(0, .01)
            for a in ("base", "chrono", "chronoc"):
                v, old = arms[a](s, e); os.makedirs(os.path.join(tmp, name, a), exist_ok=True)
                json.dump(summ(a, s, v, old, l4), open(os.path.join(tmp, name, a, f"summary_s{s}.json"), "w"))
        return os.path.join(tmp, name)
    def plus(d, e): return {k: x + e for k, x in d.items()}
    B1 = {"dot": .3, "c00": .3, "c01": .3, "c10": .3, "c11": .9}; B2 = {**B1, "c11": .3}
    w1 = world("w1", {"base": lambda s, e: (plus(B1, e), .8),
                      "chrono": lambda s, e: (plus({"dot": .4, "c00": .45, "c01": .4, "c10": .4, "c11": .3}, e), .785),
                      "chronoc": lambda s, e: (plus(B1, e + r.normal(0, .005)), .8)}, .3)
    w2 = world("w2", {"base": lambda s, e: (plus(B2, e), .8),
                      "chrono": lambda s, e: ({**plus({"dot": .4, "c00": .3, "c01": .4, "c10": .4, "c11": .3}, e), **({"c11": .93} if s <= 92 else {"c11": .9} if s == 93 else {"c11": .85} if s == 94 else {"c11": .8} if s == 95 else {})}, .775),
                      "chronoc": lambda s, e: (plus({"dot": .4, "c00": .4, "c01": .4, "c10": .4, "c11": .3}, e), .8)}, 0.)
    chk(SEEDS == S10 and DAYS == 800 and LENS == (4, 5, 6, 7) and SOLVED == .9 and R4 == ("dot", "c00", "c01", "c10")
        and NEW == {"dot": "24", "c00": "25", "c01": "26", "c10": "27", "c11": "28"}
        and ARMS == {"base": "g7_msb_df", "chrono": "g7_msb_df_chrono", "chronoc": "g7_msb_df_chronoc"} and HUMP == .8
        and KID == {"cell": "gru", "H": 90, "train_len": 7, "order": "msb", "dreamfresh": 1}, "постоянные — как в docs/2026-12-15_kid_chrono.md")
    R = load([w1]); A = analyse(R); m = meas(R["base"][90]); f = R["base"][90]["final"]["mm_len"]
    chk(abs(m["c11"] - (f["28"]["5"] * 3 + f["28"]["4"]) / 4) < 1e-12 and abs(m["r4"] - np.mean([m[k] for k in R4])) < 1e-12
        and abs(m["new"] - np.mean([m[k] for k in NEW])) < 1e-12 and abs(m["old10"] - .8) < 1e-12 and m["ign"] == .05 and m["self"] == .01
        and abs(m["r4_10"] - (m["r4"] - .1)) < 1e-12 and abs(m["r4_13"] - (m["r4"] - .2)) < 1e-12,
        "meas: средняя по длинам 4–7 (3, 10, 13 не входят), r4 — по 24–27, new — по пяти, прежние — первые 24; r4 на 10 и 13 цифрах — свои длины")
    c = A["сравнения"]
    chk(A["исходы"] == {"Ch1": 1, "Ch2": 1, "Ch3": 1, "Ch4": 1, "Ch5": A["исходы"]["Ch5"]} and A["исходы"]["Ch5"] in (None, 0)
        and abs(c["chrono − base"]["r4"][0] - .1125) < 1e-9 and abs(c["chrono − base"]["c00"][0] - .15) < 1e-9
        and abs(c["chrono − base"]["old10"][0] + .015) < 1e-9 and abs(c["chrono − base"]["c11"][0] + .6) < 1e-9
        and abs(c["chrono − base"]["new"][0] + .03) < 1e-9 and c["chrono − base"]["ign"] == [0., 0., 0.] and c["chrono − base"]["self"] == [0., 0., 0.]
        and all(A["средние"][a][k] == round(float(np.mean([meas(R[a][s])[k] for s in S10])), 4) for a in ARMS for k in KEYS),
        f"мир 1: исходы {A['исходы']}; r4 chrono − base {c['chrono − base']['r4']} (ждём 0,1125), c00 0,15, прежние −0,015, [1][1] −0,6, new −0,03")
    R2 = load([w2]); A2 = analyse(R2); c2 = A2["сравнения"]
    chk(A2["исходы"] == {"Ch1": 1, "Ch2": 0, "Ch3": 0, "Ch4": 0, "Ch5": 1} and abs(c2["chrono − base"]["r4"][0] - .075) < 1e-9
        and abs(c2["chrono − chronoc"]["r4"][0] + .025) < 1e-9 and abs(c2["chronoc − base"]["r4"][0] - .1) < 1e-9
        and A2["c11 решена (≥ 0,9 на длинах 4–7), сидов из 10"] == {"base": 0, "chrono": 4, "chronoc": 0}
        and A2["c11 в верхнем горбе (> 0,8 на длинах 4–7), сидов из 10"] == {"base": 0, "chrono": 5, "chronoc": 0},
        f"мир 2: исходы {A2['исходы']}; [1][1] решена {A2['c11 решена (≥ 0,9 на длинах 4–7), сидов из 10']}")
    chk(decide([.1, .05, .2], ">") == 1 and decide([.1, -.01, .2], ">") is None and decide([-.1, -.2, -.05], ">") == 0
        and decide([-.1, -.2, 0.], ">") == 0 and decide([0., 0., .1], ">") is None and decide([0, -.019, .1], ">", -.02) == 1
        and decide([0, -.02, .1], ">", -.02) is None and decide([-.03, -.04, -.02], ">", -.02) == 0 and decide(None, ">") is None
        and decide([0., float("nan"), float("nan")], ">") is None and decide([0., float("nan"), -1.], ">") is None and decide([.1, .05, .2], "<") is None,
        "decide: строго выше порога — 1, верхний край не выше — 0, иначе None; nan и не «>» — None")
    os.makedirs(os.path.join(tmp, "k", "chrono"), exist_ok=True)
    shutil.copy(os.path.join(w1, "chrono", "summary_s93.json"), os.path.join(tmp, "k", "chrono", "summary_s93.json"))
    bad = {"сид в двух файлах": analyse(load([w1, os.path.join(tmp, "k")]))}
    for nm, arm, s, fn in (("нет сида", "chronoc", 95, None), ("контроль без постоянного смещения", "chronoc", 91, lambda d: d["cfg"].update(chrono_const=0)),
                           ("день 700", "base", 92, lambda d: d.update(days=700)), ("база с chrono", "base", 93, lambda d: d["cfg"].update(chrono=10)),
                           ("chrono без chrono", "chrono", 94, lambda d: d["cfg"].update(chrono=None)), ("chrono с T 5", "chrono", 96, lambda d: d["cfg"].update(chrono=5)),
                           ("chrono с постоянным", "chrono", 97, lambda d: d["cfg"].update(chrono_const=1)),
                           ("нет сида 90 у базы", "base", 90, None), ("день 900", "chrono", 92, lambda d: d.update(days=900)),
                           ("chrono с H 180", "chrono", 95, lambda d: d["cfg"].update(H=180)), ("база с ms60", "base", 96, lambda d: d["cfg"].update(maxstage_new=60)),
                           ("chronoc с другим lr", "chronoc", 97, lambda d: d["cfg"].update(lr=.002)), ("база lsb", "base", 98, lambda d: d["cfg"].update(order="lsb")),
                           ("chrono без сна dreamfresh", "chrono", 99, lambda d: d["cfg"].update(dreamfresh=0)),
                           ("все ветви lsb", "*", 93, lambda d: d["cfg"].update(order="lsb")), ("все ветви ms60", "*", 92, lambda d: d["cfg"].update(maxstage_new=60))):
        Rx = load([w1])
        if fn is None: del Rx[arm][s]
        else:
            for ax in (ARMS if arm == "*" else [arm]): fn(Rx[ax][s])
        bad[nm] = analyse(Rx)
    chk(all(x["замок"] and x["исходы"] == {k: None for k in ("Ch1", "Ch2", "Ch3", "Ch4", "Ch5")} for x in bad.values()) and not A["замок"] and not A2["замок"],
        f"замки ({', '.join(bad)}) — все исходы None; без них замка нет")
    pil = os.path.join(tmp, "pilot"); os.makedirs(pil)
    for s in S10:
        d = json.load(open(os.path.join(w1, "base", f"summary_s{s}.json"))); d["final"].pop("mm_struct")  # у пилота замера ещё не было
        if s == 95: d["final"]["self"] = .02
        json.dump(d, open(os.path.join(pil, f"summary_s{s}.json"), "w"))
    P = load([pil], sub=False)["pilot"]; V = vs_pilot(R, P)
    P2 = {s: json.loads(json.dumps(P[s])) for s in S10}
    for s in S10: P2[s]["final"]["mm_len"]["24"] = {k: x - .05 for k, x in P2[s]["final"]["mm_len"]["24"].items()}
    P3 = {s: json.loads(json.dumps(P[s])) for s in S10 if s != 99}
    chk(V["сидов бит в бит (поля итога пилота)"] == 9 and V["Ch0"] == 1 and V["r4: база − пилот"] == [0., 0., 0.]
        and vs_pilot(R, P2)["Ch0"] == 0 and abs(vs_pilot(R, P2)["r4: база − пилот"][0] - .0125) < 1e-9 and vs_pilot(R, P3)["Ch0"] is None,
        f"Ch0: {V}; пилот ниже на 0,05 по задаче 24 — 0; без сида 99 — None")
    out = os.path.join(tmp, "a.json"); buf = io.StringIO()
    with contextlib.redirect_stdout(buf): Am = main([w2, "--json", out, "--pilot", pil])
    js = json.load(open(out))
    chk(js["исходы"] == {"Ch1": 1, "Ch2": 0, "Ch3": 0, "Ch4": 0, "Ch5": 1} and Am["исходы"] == js["исходы"] and js["замок"] == []
        and js["база против пилота MATMUL-2"]["Ch0"] == 1 and "исходы " in buf.getvalue(), "main: --json пишет те же исходы, --pilot даёт Ch0")
    # --- проверки проверяющего (набор B, 15.12): интервал на неравных разностях, пары, меры и пороги исходов, среднее прежних, порог decide
    # по умолчанию, решённые на крайних сидах, Ch0 на неравных разностях, при повторе сида в пилоте и без сида базы, main на трёх папках
    chk(decide([.0002, .0001, .0003], ">") == 1, "decide: порог по умолчанию — 0 (нижний край 0,0001 — уже 1)")
    so = json.loads(json.dumps(R["base"][90])); so["final"]["ood10_per"] = [.9] + [.5] * 23 + [.1] * 5
    chk(abs(meas(so)["old10"] - (.9 + .5 * 23) / 24) < 1e-12, "meas: прежние — среднее первых 24 (не медиана)")
    dd = lambda s: .02 + .01 * (s - 94.5)  # разности по сидам неравны: интервал не вырожден
    w3 = world("w3", {"base": lambda s, e: (plus(B2, e), .8),
                      "chrono": lambda s, e: ({**plus(B2, e + dd(s)), "c11": .95 if s in (90, 99) else .3}, .8),
                      "chronoc": lambda s, e: (plus(B2, e), .8)}, 0.)
    calls = []; dec0 = decide
    def rec(ci, rel, thr=None):
        calls.append((ci, rel, thr)); return dec0(ci, rel) if thr is None else dec0(ci, rel, thr)
    globals()["decide"] = rec
    try: A3 = analyse(load([w3]))
    finally: globals()["decide"] = dec0
    c3 = A3["сравнения"]; h3 = 2.262157 * np.std([dd(s) for s in S10], ddof=1) / np.sqrt(10)  # t₀,₉₇₅ (df 9) — по таблице, не tq
    where = [([(p, k) for p in c3 for k in c3[p] if c3[p][k] is ci], rel, thr) for ci, rel, thr in calls]
    chk(where == [([("chrono − base", "r4")], ">", None), ([("chrono − chronoc", "r4")], ">", None), ([("chrono − base", "old10")], ">", -.02),
                  ([("chrono − base", "c00")], ">", None), ([("chronoc − base", "r4")], ">", None)], f"исходы Ch1–Ch5: свои пары, меры и пороги {where}")
    chk(np.allclose(c3["chrono − base"]["r4"], [.02, .02 - h3, .02 + h3], atol=1.5e-4) and A3["исходы"]["Ch1"] is None
        and A3["c11 решена (≥ 0,9 на длинах 4–7), сидов из 10"] == {"base": 0, "chrono": 2, "chronoc": 0}
        and A3["c11 в верхнем горбе (> 0,8 на длинах 4–7), сидов из 10"] == {"base": 0, "chrono": 2, "chronoc": 0},
        f"мир 3: неравные разности — 95-процентный интервал по всем 10 сидам {c3['chrono − base']['r4']} (ждём 0,02 ± {h3:.4f}); [1][1] решена у сидов 90 и 99")
    P4 = {s: json.loads(json.dumps(P[s])) for s in S10}
    for s in S10:
        for t in ("24", "25", "26", "27"): P4[s]["final"]["mm_len"][t] = {k: x - (.01 + .01 * (s - 94.5)) for k, x in P4[s]["final"]["mm_len"][t].items()}
    V4 = vs_pilot(R, P4); h4 = 2.262157 * .01 * np.std(np.arange(10), ddof=1) / np.sqrt(10)
    pdup = os.path.join(tmp, "pilot_dup"); os.makedirs(pdup); shutil.copy(os.path.join(pil, "summary_s95.json"), pdup)
    Rb = load([w1]); del Rb["base"][90]
    os.makedirs(os.path.join(tmp, "kb", "base")); shutil.copy(os.path.join(w1, "base", "summary_s91.json"), os.path.join(tmp, "kb", "base"))
    Rd = load([w1, os.path.join(tmp, "kb")])  # сид 91 базы в двух файлах: Ch1–Ch5 заперты, Ch0 — None
    chk(np.allclose(V4["r4: база − пилот"], [.01, .01 - h4, .01 + h4], atol=1.5e-4) and V4["Ch0"] == 1
        and vs_pilot(R, load([pil, pdup], sub=False)["pilot"])["Ch0"] is None and vs_pilot(Rb, P)["Ch0"] is None and vs_pilot(Rd, P)["Ch0"] is None,
        f"Ch0: неравные разности — 95-процентный интервал по 10 сидам {V4['r4: база − пилот']}; повтор сида в пилоте и нет сида базы — None")
    for nm, ss in (("ja", range(90, 94)), ("jb", range(94, 97)), ("jc", range(97, 100))):
        for a in ARMS:
            os.makedirs(os.path.join(tmp, nm, a))
            for s in ss: shutil.copy(os.path.join(w2, a, f"summary_s{s}.json"), os.path.join(tmp, nm, a))
    for nm, ss in (("pa", range(90, 94)), ("pb", range(94, 98)), ("pc", range(98, 100))):
        os.makedirs(os.path.join(tmp, nm))
        for s in ss: shutil.copy(os.path.join(pil, f"summary_s{s}.json"), os.path.join(tmp, nm))
    out3 = os.path.join(tmp, "b.json"); buf3 = io.StringIO()
    with contextlib.redirect_stdout(buf3):
        A5 = main([os.path.join(tmp, x) for x in ("ja", "jb", "jc")] + ["--json", out3, "--pilot"] + [os.path.join(tmp, x) for x in ("pa", "pb", "pc")])
    lines = buf3.getvalue().splitlines()
    chk(A5["исходы"] == js["исходы"] and A5["замок"] == [] and json.load(open(out3))["база против пилота MATMUL-2"] == js["база против пилота MATMUL-2"]
        and all(any(l.startswith(k + " ") for l in lines) for k in A5), "main: три папки заданий и три папки пилота — как одна; печатается каждый раздел")
    # --- проверки проверяющего (набор B2, 15.12): r4 на 10 и 13 цифрах при неравных задачах и в сравнениях; замок малыша по каждому ключу KID
    # у всех трёх ветвей разом (сиды 90 и 99; ключа нет — тоже «не тот»), с именем каждой ветви в причине; сверка ветвей по каждому прочему ключу cfg
    so2 = json.loads(json.dumps(R["base"][90]))
    for k, t in NEW.items():
        so2["final"]["mm_len"][t]["10"] = {"dot": .11, "c00": .23, "c01": .37, "c10": .41, "c11": .97}[k]
        so2["final"]["mm_len"][t]["13"] = {"dot": .05, "c00": .13, "c01": .29, "c10": .31, "c11": .83}[k]
    m2 = meas(so2)
    chk(abs(m2["r4_10"] - .28) < 1e-12 and abs(m2["r4_13"] - .195) < 1e-12 and m2["r4"] == m["r4"],
        f"meas: r4 на 10 и 13 цифрах — среднее задач 24–27 своей длины при неравных задачах ({m2['r4_10']:.4f} и {m2['r4_13']:.4f}; ждём 0,28 и 0,195)")
    chk(all(k in c["chrono − base"] and abs(c["chrono − base"][k][0] - .1125) < 1e-9 for k in ("r4_10", "r4_13"))
        and all(k in A["средние"][a] and abs(A["средние"][a][k] - A["средние"][a]["r4"] + d) < 1.5e-4 for a in ARMS for k, d in (("r4_10", .1), ("r4_13", .2))),
        "мир 1: r4 на 10 и 13 цифрах — в средних (r4 − 0,1 и r4 − 0,2) и в сравнениях (chrono − base 0,1125)")
    def lockx(s, arms, fn):
        Rx = load([w1])
        for ax in arms: fn(Rx[ax][s]["cfg"])
        return analyse(Rx)
    NONE = {k: None for k in ("Ch1", "Ch2", "Ch3", "Ch4", "Ch5")}
    ALT = {"cell": "rnn", "H": 180, "train_len": 3, "order": "lsb", "dreamfresh": 0}  # значения соседних ветвей и FULL lab.py
    kid = {f"все ветви {k} {v}, сид 90": (90, lockx(90, ARMS, lambda cf, k=k, v=v: cf.update({k: v}))) for k, v in ALT.items()}
    kid.update({f"все ветви без ключа {k}, сид 99": (99, lockx(99, ARMS, lambda cf, k=k: cf.pop(k))) for k in KID})
    kid["все ветви ms60, сид 99"] = (99, lockx(99, ARMS, lambda cf: cf.update(maxstage_new=60)))
    chk(set(ALT) == set(KID) and all(x["исходы"] == NONE and all(any(w.startswith(f"{a}, сид {s}: малыш не тот") for w in x["замок"]) for a in ARMS)
                                     for s, x in kid.values()), f"замок малыша по каждому ключу у всех ветвей разом, причина названа у каждой ветви ({', '.join(kid)})")
    other = [k for k in summ("base", 90, B1, .8, 0.)["cfg"] if k not in KID]
    one = {}
    for i, k in enumerate(other):
        s, a = (90, 99)[i % 2], list(ARMS)[i % 3]
        one[f"{a}: {k} другой, сид {s}"] = (s, a, k, lockx(s, [a], lambda cf, k=k: cf.update({k: cf[k] + 1 if isinstance(cf[k], (int, float)) else cf[k] + "_x"})))
    one["chronoc: лишний ключ ema, сид 99"] = (99, "chronoc", "ema", lockx(99, ["chronoc"], lambda cf: cf.update(ema=1)))
    one["chrono: нет ключа wd, сид 90"] = (90, "chrono", "wd", lockx(90, ["chrono"], lambda cf: cf.pop("wd")))
    # сверка ветвей между собой заменена полной сверкой cfg с CFG_REG (находка B2-1): ждём причину «<ветвь>, сид <s>: малыш не тот» с именем ключа
    chk(len(other) == 12 and all(x["исходы"] == NONE and x["замок"] == [f"{a}, сид {s}: малыш не тот — cfg не как в регистрации по ключам {[k]}"]
                                 for s, a, k, x in one.values()),
        f"сверка ветвей сида по каждому прочему ключу cfg lab.py ({len(other)}), лишнему и пропавшему ключу; сиды 90 и 99")
    # --- полная сверка cfg с CFG_REG (находки B2-1, B2-2; мои проверки, 15.12): общая правка каждого прочего ключа у всех трёх ветвей разом,
    # лишний и пропавший ключ у всех ветвей, ms60 у всех; у каждой ветви — ровно одна причина «малыш не тот» с именем ровно этого ключа
    chk(CFG_REG == {"curio": 1, "pain": 1, "mood": 1, "decay": 1, "sleep": 1, "dream": "good", "ewc": 20.0, "H": 90, "lr": 0.001, "cell": "gru",
                    "noise": 0.0, "wd": 0.0, "focal": 0.0, "curio_mode": "ign", "train_len": 7, "order": "msb", "dreamfresh": 1} and CHRONO == ("chrono", "chrono_const"),
        "CFG_REG — 17 ключей cfg пилота MATMUL-2 (= {**FULL, **CFG['g7_msb_df']} kid/lab.py; сверка с lab.py — в задании проверки)")
    allk = {}
    for i, k in enumerate(other):
        s = (99, 90)[i % 2]
        allk[f"все ветви: {k} другой, сид {s}"] = (s, k, lockx(s, ARMS, lambda cf, k=k: cf.update({k: cf[k] + 1 if isinstance(cf[k], (int, float)) else cf[k] + "_x"})))
    allk["все ветви: лишний ключ ema, сид 90"] = (90, "ema", lockx(90, ARMS, lambda cf: cf.update(ema=1)))
    allk["все ветви: нет ключа wd, сид 99"] = (99, "wd", lockx(99, ARMS, lambda cf: cf.pop("wd")))
    allk["все ветви ms60, сид 99"] = (99, "maxstage_new", kid["все ветви ms60, сид 99"][1])
    chk(len(allk) == 15 and all(x["исходы"] == NONE and sorted(x["замок"]) == sorted(f"{a}, сид {s}: малыш не тот — cfg не как в регистрации по ключам {[k]}" for a in ARMS)
                                for s, k, x in allk.values()),
        f"полная сверка cfg: общая правка у всех ветвей по каждому прочему ключу ({len(other)}), лишний и пропавший ключ, ms60 — у каждой ветви ровно одна причина с этим ключом")
    multi = lockx(95, ["chronoc"], lambda cf: (cf.update(lr=.002, H=180, ema=1), cf.pop("wd")))
    empty = lockx(94, ["base"], lambda cf: cf.clear())
    chk(multi["замок"] == [f"chronoc, сид 95: малыш не тот — cfg не как в регистрации по ключам {['H', 'ema', 'lr', 'wd']}"]
        and empty["замок"] == [f"base, сид 94: малыш не тот — cfg не как в регистрации по ключам {sorted(CFG_REG)}"] and empty["исходы"] == NONE,
        "причина замка: все несовпавшие ключи ветви, по алфавиту (четыре ключа сразу; пустой cfg — все 17)")  # проверяющий, B3
    Rf = load([w1]); Pf = load([pil], sub=False)["pilot"]
    def pil_x(fn):
        Px = {s: json.loads(json.dumps(Pf[s])) for s in S10}; fn(Px); return vs_pilot(Rf, Px)
    def base_x(fn):
        Rx = load([w1]); fn(Rx["base"]); return vs_pilot(Rx, Pf)
    v0 = {"пилот ms60, сид 97": (pil_x(lambda Px: Px[97]["cfg"].update(maxstage_new=60)), [("пилот", 97)]),
          "пилот день 700, сид 90": (pil_x(lambda Px: Px[90].update(days=700)), [("пилот", 90)]),
          "пилот день 900, сид 98": (pil_x(lambda Px: Px[98].update(days=900)), [("пилот", 98)]),
          "весь пилот с lr 0,002": (pil_x(lambda Px: [Px[s]["cfg"].update(lr=.002) for s in S10]), [("пилот", s) for s in S10]),
          "пилот с chrono, сид 99": (pil_x(lambda Px: Px[99]["cfg"].update(chrono=10)), [("пилот", 99)]),
          "база без ewc, сид 99": (base_x(lambda B: B[99]["cfg"].pop("ewc")), [("база", 99)]),
          "база день 799, сид 93": (base_x(lambda B: B[93].update(days=799)), [("база", 93)])}
    chk(all(v["Ch0"] is None and v["почему"] == f"день или cfg не как в регистрации: {who}" for v, who in v0.values()) and vs_pilot(Rf, Pf)["Ch0"] == 1,
        f"Ch0: пилот или база не как в регистрации (день, cfg, ключ chrono) — None с перечнем ({', '.join(v0)}); верный пилот — 1")
    shutil.rmtree(tmp)
    print("ИТОГ:", "самопроверка прошла" if good else "ЕСТЬ ПРОВАЛЫ"); return good


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
