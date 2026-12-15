"""Волна chrono (KIDLAB-01; поиск апгрейдов 15.12, № 36): ветви g7_msb_df (база, перезапуск), g7_msb_df_chrono и g7_msb_df_chronoc (контроль)
на уроках матриц (KID_TASKS=matmul), сиды 90–99, 800 дней; три ветви одного сида — в одном задании, на одной машине. Ожидания и план разбора —
docs/2026-12-15_kid_chrono.md (до прогона).
python3 kid/chrono_read.py ПАПКА_ЗАДАНИЯ... [--json out.json] [--pilot ПАПКИ_ПИЛОТА_MATMUL-2...]   (в папке задания — base, chrono, chronoc;
--pilot — последним: всё после него — папки пилота)
python3 kid/chrono_read.py --selftest
Меры по сиду (итог дня 800, summary_s*.json):
- точность каждой из 5 задач матриц (24 — строка на столбец, 25–28 — клетки 2×2) на числах ровно 4, 5, 6 и 7 цифр (final.mm_len, средняя по 4 длинам);
- r4 — среднее по четырём задачам без двух горбов в пилоте MATMUL-2 (24, 25, 26, 27); клетка [1][1] (28) в пилоте — 0,67–0,69 или 0,90–1,0,
  поэтому она — доля решённых (≥ 0,9), описательно; new — среднее по всем пяти, описательно;
- «прежние, 10 цифр» — средняя точность прежних 24 задач на 10 цифрах (final.ood10_per[0:24]);
- незнание и самообман — final.ign, final.self (как в kid/lab.py), описательно.
Сравнения — парный t по сидам (kid/tstat.py: ddof 1, t₀,₉₇₅ с df 9, 4 знака). Исход ожидания: 1 — весь интервал строго на предсказанной стороне
порога, 0 — весь на другой (верхний край не выше порога), None — накрывает порог.
Ch0 (с --pilot): перезапуск базы против пилота MATMUL-2 по r4 — 1, если интервал накрывает 0 (повтор по существу), иначе 0; рядом — число сидов,
у которых итог совпал бит в бит по полям итога пилота (у нынешнего кода есть ещё mm_struct — замер добавлен после пилота).
Замок (все исходы Ch1–Ch5 None): не у всех трёх ветвей все сиды 90–99, день не 800, ветвь не та или один сид в двух файлах."""
import contextlib, glob, io, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = {"base": "g7_msb_df", "chrono": "g7_msb_df_chrono", "chronoc": "g7_msb_df_chronoc"}
SEEDS = list(range(90, 100)); DAYS = 800; LENS = (4, 5, 6, 7); SOLVED = .9
NEW = {"dot": "24", "c00": "25", "c01": "26", "c10": "27", "c11": "28"}
R4 = ("dot", "c00", "c01", "c10")
KEYS = list(NEW) + ["r4", "new", "old10", "ign", "self"]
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
    return why


def diffs(R, x, y, key):
    return paired_t([meas(R[x][s])[key] - meas(R[y][s])[key] for s in SEEDS])


def analyse(R):
    why = locks(R); out = {"замок": why}
    if why: return {**out, "исходы": {k: None for k in ("Ch1", "Ch2", "Ch3", "Ch4", "Ch5")}}
    out["средние"] = {a: {k: round(float(np.mean([meas(R[a][s])[k] for s in SEEDS])), 4) for k in KEYS} for a in ARMS}
    out["c11 решена (≥ 0,9 на длинах 4–7), сидов из 10"] = {a: int(sum(meas(R[a][s])["c11"] >= SOLVED for s in SEEDS)) for a in ARMS}
    out["сравнения"] = {f"{x} − {y}": {k: diffs(R, x, y, k) for k in KEYS} for x, y in PAIRS}
    c = out["сравнения"]
    out["исходы"] = {"Ch1": decide(c["chrono − base"]["r4"], ">"), "Ch2": decide(c["chrono − chronoc"]["r4"], ">"),
                     "Ch3": decide(c["chrono − base"]["old10"], ">", -.02), "Ch4": decide(c["chrono − base"]["c00"], ">"),
                     "Ch5": decide(c["chronoc − base"]["r4"], ">")}
    return out


def vs_pilot(R, P):
    """Ch0: база этой волны против пилота MATMUL-2 (тот же код ветви; машины могут быть разными — ERRORS № 406)."""
    if not all(s in P for s in SEEDS) or not all(s in R["base"] for s in SEEDS) or P.get("_dup"): return {"Ch0": None, "почему": "не все сиды"}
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
        mm = {t: {str(L): v[k] for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)} for k, t in NEW.items()}
        mm[NEW["c11"]]["4"] = v["c11"] + l4; mm[NEW["c11"]]["3"] = .99
        cfg = {"chrono": None if a == "base" else 10, **({"chrono_const": 1} if a == "chronoc" else {})}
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
                      "chrono": lambda s, e: ({**plus({"dot": .4, "c00": .3, "c01": .4, "c10": .4, "c11": .3}, e), **({"c11": .93} if s <= 92 else {"c11": .9} if s == 93 else {})}, .775),
                      "chronoc": lambda s, e: (plus({"dot": .4, "c00": .4, "c01": .4, "c10": .4, "c11": .3}, e), .8)}, 0.)
    chk(SEEDS == S10 and DAYS == 800 and LENS == (4, 5, 6, 7) and SOLVED == .9 and R4 == ("dot", "c00", "c01", "c10")
        and NEW == {"dot": "24", "c00": "25", "c01": "26", "c10": "27", "c11": "28"}
        and ARMS == {"base": "g7_msb_df", "chrono": "g7_msb_df_chrono", "chronoc": "g7_msb_df_chronoc"}, "постоянные — как в docs/2026-12-15_kid_chrono.md")
    R = load([w1]); A = analyse(R); m = meas(R["base"][90]); f = R["base"][90]["final"]["mm_len"]
    chk(abs(m["c11"] - (f["28"]["5"] * 3 + f["28"]["4"]) / 4) < 1e-12 and abs(m["r4"] - np.mean([m[k] for k in R4])) < 1e-12
        and abs(m["new"] - np.mean([m[k] for k in NEW])) < 1e-12 and abs(m["old10"] - .8) < 1e-12 and m["ign"] == .05 and m["self"] == .01,
        "meas: средняя по длинам 4–7 (3, 10, 13 не входят), r4 — по 24–27, new — по пяти, прежние — первые 24")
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
        and A2["c11 решена (≥ 0,9 на длинах 4–7), сидов из 10"] == {"base": 0, "chrono": 4, "chronoc": 0},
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
                           ("chrono с постоянным", "chrono", 97, lambda d: d["cfg"].update(chrono_const=1))):
        Rx = load([w1])
        if fn is None: del Rx[arm][s]
        else: fn(Rx[arm][s])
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
    shutil.rmtree(tmp)
    print("ИТОГ:", "самопроверка прошла" if good else "ЕСТЬ ПРОВАЛЫ"); return good


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
