"""Сводка SOCIAL-3 — вырастить мозг или добавить партнёра (kid/partner.py; устройство и ожидания — docs/2026-12-15_kid_partner.md).
python3 kid/partner_read.py <папки с {ветвь}_s{сид}.json ...> [--ceiling потолок.json] [--json out.json] [--final 300000] [--early 30000] [--seeds 12,13,14 — только сухой прогон]
python3 kid/partner_read.py --selftest
«Точность» — средняя по 8 новым задачам на длинах 1–7 (new_in) в последней точке; последняя точка должна быть шагом --final.
Интервал — парный t по сидам 0–11 (ddof 1, t₀,₉₇₅; kid/tstat.py): у ветвей одного сида одно детство (отпечаток child_sha; все ветви сида —
в одном задании) и один поток данных новых уроков. Берутся только сиды 0–11.
Исход ожидания — из трёх значений (по проверке кода до запуска): 1 — весь интервал на предсказанной стороне порога, 0 — весь на другой,
None — интервал накрывает порог или нет всех сидов. Ожидания о точке перехода — по точечной оценке v*. Если отпечатки детства у сида
расходятся, все исходы None. Проверки исправности (S1–S4) — не в калибровку.
Типы задач заданы до запуска:
- по тому, что нужно из b одиночке (по проверке кода): последняя цифра — (a+b), (a·b), (a−b) mod 10; часть цифр — a > b, 2×2; все цифры —
  переносы, Σ aₜbₜ; a ≡ b (mod 9) — отдельно (в лестнице у всех ступеней на уровне угадывания 0,91);
- по тому, где партнёр-клетки слабы в лестнице (cellsd и cells при M — 0,64–0,78 на Σ aₜbₜ и 2×2 и 0,997–1,0 на остальных, кроме mod 9):
  «партнёр силён» — (a+b), (a·b), (a−b), a > b, переносы; «партнёр слаб» — Σ aₜbₜ, 2×2.
Точка перехода v* — видимость b, при которой рост сравнивается с партнёром: по средним кривым grow_v (v = 0; 0,5; 0,75; 0,9; 0,95; 1)
линейная интерполяция между соседними v, от v = 1 вниз до первой точки, где рост проигрывает. «выше 1» — рост проигрывает и при v = 1;
«ниже 0» — не проигрывает и при v = 0. Интервал — бутстреп сидов (2 000 повторов, процентильный, описательно; «выше 1» считается как 1,
«ниже 0» — как 0, их доли печатаются). По задаче v* даётся, только если партнёр выше угадывания на ≥ 0,05.
Потолок по информации (kid/partner_ceiling.py, если дан): доля потолка у роста; нулевая точка перехода — где «потолок(v) − (1 − grow100)»
сравнивается с партнёром (рост теряет до потолка столько же, сколько при полном зрении)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

GROWV = [("grow0", 0.), ("grow50", .5), ("grow75", .75), ("grow90", .9), ("grow95", .95), ("grow100", 1.)]
ARMS = [a for a, _ in GROWV] + ["growr100", "see100", "cells", "cellscut", "talk", "cut", "scratch", "scratchcells"]
PRESERVE = ["grow100", "grow95", "grow90", "grow75", "grow50", "grow0", "see100", "cells", "cellscut", "talk", "cut"]
SEEDS = list(range(12)); ALL8 = list(range(8))
TYPES = {"последняя цифра": [0, 1, 2], "часть цифр": [3, 7], "все цифры": [5, 6], "mod 9": [4]}
PARTNER = {"партнёр силён": [0, 1, 2, 3, 5], "партнёр слаб": [6, 7]}
FINAL, EARLY = 300000, 30000


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f))
            if "child_sha" in d and d["seed"] in SEEDS: runs.setdefault(d["arm"], {})[d["seed"]] = d
    return runs


def point(d, step=None):
    if step is None: return d["curve"][-1]
    return next((c for c in d["curve"] if c["step"] == step), None)


def val(d, key="new_in", step=None, tasks=ALL8):
    """Среднее по задачам tasks в точке; особые ключи: forget — старые 1–7 в конце детства минус в точке; auc — среднее new_in по точкам > 0."""
    if key == "forget": return float(np.mean(d["child"][-1]["old_in"]) - np.mean(point(d, step)["old_in"]))
    if key == "auc": return float(np.mean([np.mean([c["new_in"][j] for j in tasks]) for c in d["curve"] if c["step"] > 0]))
    p = point(d, step)
    if p is None or key not in p: return None
    return float(np.mean([p[key][j] for j in tasks]))


def full(runs, arms): return all(set(SEEDS) <= set(runs.get(a, {})) for a in arms)
def mean(runs, arm, key="new_in", step=None, tasks=ALL8): return float(np.mean([val(runs[arm][s], key, step, tasks) for s in SEEDS]))


def diff(runs, x, y, key="new_in", step=None, tasks=ALL8, key_y=None):
    """x − y по сидам 0–11: [среднее, нижняя, верхняя] парного t; None, если нет всех сидов или точки."""
    if not full(runs, [x, y]): return None
    d = [(val(runs[x][s], key, step, tasks), val(runs[y][s], key_y or key, step, tasks)) for s in SEEDS]
    if any(p is None or q is None for p, q in d): return None
    return paired_t([p - q for p, q in d])


def decide(ci, rel, thr=0.):
    """Исход из трёх значений по интервалу: rel ">" или ">=" — предсказано выше порога, "<" — ниже."""
    if ci is None: return None
    m, lo, hi = ci
    if rel in (">", ">="): return 1 if (lo > thr if rel == ">" else lo >= thr) else 0 if hi < thr else None
    return 1 if hi < thr else 0 if lo > thr else None


def crossover(g, c):
    vs = sorted(g); d = {v: g[v] - c for v in vs}
    if d[vs[-1]] < 0: return "выше 1"
    for lo, hi in zip(vs[-2::-1], vs[::-1]):
        if d[lo] < 0: return round(lo + (hi - lo) * (-d[lo]) / (d[hi] - d[lo]), 4)
    return "ниже 0"


def num(x): return 1. if x == "выше 1" else 0. if x == "ниже 0" else x


def cross_stats(runs, partner, tasks=ALL8, pkey="new_in", B=2000, shift=None):
    """v* по средним кривым роста (new_in) против партнёра (pkey); shift — {v: поправка к росту} (нулевая модель по потолку)."""
    arms = [a for a, _ in GROWV]
    if not full(runs, arms + [partner]): return None
    def curve(ss): return {v: float(np.mean([val(runs[a][s], "new_in", None, tasks) for s in ss])) + (shift(v, ss) if shift else 0.) for a, v in GROWV}
    def part(ss): return float(np.mean([val(runs[partner][s], pkey, None, tasks) for s in ss]))
    v0 = crossover(curve(SEEDS), part(SEEDS)); r = np.random.default_rng(0); vals = []
    for _ in range(B):
        ss = list(r.choice(SEEDS, len(SEEDS))); vals.append(crossover(curve(ss), part(ss)))
    return {"v*": v0, "бутстреп 2,5–50–97,5 %": [round(float(np.percentile([num(x) for x in vals], q)), 4) for q in (2.5, 50, 97.5)],
            "доля «выше 1»": round(vals.count("выше 1") / B, 4), "доля «ниже 0»": round(vals.count("ниже 0") / B, 4)}


def guess_in():
    import social_read
    return [float(x) for x in social_read.base_rates()["in"]]


def speed(d, guess, frac=.9):
    """Шаг, на котором прирост над угадыванием (длины 1–7) впервые достиг frac от итогового; None, если итог не выше угадывания (как в kid/levels_read.py)."""
    fin = np.mean(d["curve"][-1]["new_in"]) - guess
    if fin <= 0: return None
    return next(c["step"] for c in d["curve"] if np.mean(c["new_in"]) - guess >= frac * fin)


def table(runs, guess):
    out = {}
    for a in ARMS:
        r = {s: d for s, d in runs.get(a, {}).items() if s in SEEDS}
        if not r: continue
        ss = sorted(r); d0 = r[ss[0]]; row = {"n": len(r), "v": d0["v"], "params": d0["params"], "steps1": d0["steps1"], "steps2": d0["steps2"], "reps": d0.get("reps")}
        for k in ("new_in", "new_ood", "old_in", "old_ood", "new_in_A", "new_in_B", "new_in_mute", "new_in_cut", "new_in_joint", "new_ood_cut", "new_ood_mute", "new_ood_joint"):
            if k in d0["curve"][-1]: row[k] = round(float(np.mean([val(r[s], k) for s in ss])), 4)
        for name, ts in {**TYPES, **PARTNER}.items(): row[name] = round(float(np.mean([val(r[s], "new_in", None, ts) for s in ss])), 4)
        e = [val(r[s], "new_in", EARLY) for s in ss]; row["new_in_early"] = round(float(np.mean(e)), 4) if all(x is not None for x in e) else None
        row["auc"] = round(float(np.mean([val(r[s], "auc") for s in ss])), 4)
        if d0["child"]: row["child_old_in"] = round(float(np.mean([np.mean(r[s]["child"][-1]["old_in"]) for s in ss])), 4); row["forget"] = round(float(np.mean([val(r[s], "forget") for s in ss])), 4)
        sp = [speed(r[s], float(np.mean(guess))) for s in ss]; sp = [x for x in sp if x is not None]; row["speed90"] = int(np.median(sp)) if sp else None
        row["by_task_new_in"] = [round(float(v), 4) for v in np.mean([r[s]["curve"][-1]["new_in"] for s in ss], 0)]
        out[a] = row
    return out


def checks(runs):
    """Детство одно у ветвей сида; сохранение функции при сборке (preserve: |ΔP| < 1e-4, смен ответа нет); шаги; процессоры."""
    sha = {}; bad_sha = []
    for a, r in runs.items():
        for s, d in r.items():
            if d["child_sha"] is None: continue
            if s in sha and sha[s] != d["child_sha"]: bad_sha.append((a, s))
            sha.setdefault(s, d["child_sha"])
    pres = [(a, s, d["preserve"]) for a in PRESERVE for s, d in runs.get(a, {}).items() if not (d.get("preserve") and d["preserve"]["maxdp"] < 1e-4 and d["preserve"]["flips"] == 0)]
    steps = sorted({(d["steps1"], d["steps2"], d["curve"][-1]["step"]) for r in runs.values() for d in r.values()})
    cpus = sorted({str(d.get("cpu")) for r in runs.values() for d in r.values()})
    return {"детство расходится (ветвь, сид)": bad_sha, "функция A не сохранилась (ветвь, сид, preserve)": pres, "шаги (детство, уроки, последняя точка)": steps,
            "процессоры": cpus, "сидов по ветвям": {a: sorted(r) for a, r in runs.items()}}


def ceil_of(ceil, v, tasks=ALL8):
    return float(np.mean([ceil["ceiling"][str(v)]["task"][j] for j in tasks]))


def full_vis(runs, arm, ref="grow100"):
    """Рост при 0 < v < 1 на примерах, где видны все цифры b (по всем маскам) против grow100 на тех же задачах и длинах с теми же весами;
    по сидам: [среднее, нижняя, верхняя] парного t разности, и обе точности."""
    if not full(runs, [arm, ref]) or "new_len_full" not in runs[arm][SEEDS[0]]["curve"][-1]: return None
    xs, ys = [], []
    for s in SEEDS:
        F = runs[arm][s]["curve"][-1]["new_len_full"]; L = runs[ref][s]["curve"][-1]["new_len"]
        n = sum(F[j][t][1] for j in ALL8 for t in range(7)); xs.append(sum(F[j][t][0] for j in ALL8 for t in range(7)) / n)
        ys.append(sum(F[j][t][1] * L[j][t] for j in ALL8 for t in range(7)) / n)
    return {"на полной видимости": round(float(np.mean(xs)), 4), f"{ref} на тех же примерах": round(float(np.mean(ys)), 4), "разность": paired_t(np.array(xs) - np.array(ys))}


def expectations(runs, ceil=None):
    """Ожидания записаны в docs/2026-12-15_kid_partner.md до запуска. Исход: 1, 0 или None."""
    E = {}; c = checks(runs); lock = bool(c["детство расходится (ветвь, сид)"])
    final_ok = all(d["curve"][-1]["step"] == FINAL for r in runs.values() for d in r.values())
    def put(name, outcome, **kw): E[name] = {"исход": None if lock or not final_ok else outcome, **kw}
    def sign(name, x, y, rel, thr=0., key="new_in", step=None):
        ci = diff(runs, x, y, key, step); put(name, decide(ci, rel, thr), **{f"{x} − {y}" + (f", шаг {step}" if step else "") + (f", {key}" if key != "new_in" else ""): ci})
    # проверки исправности (не в калибровку)
    sign("S1", "grow0", "cells", "<")
    E["S1"]["вид"] = "проверка исправности"
    have = full(runs, PRESERVE); put("S2", int(not c["функция A не сохранилась (ветвь, сид, preserve)"]) if have else None, вид="проверка исправности",
                                     нарушения=c["функция A не сохранилась (ветвь, сид, preserve)"])
    if full(runs, ["grow100"]):
        ch = [float(np.mean(runs["grow100"][s]["child"][-1]["old_in"])) for s in SEEDS]
        put("S3", int(np.mean(ch) >= .8), вид="проверка исправности", **{"детство: старые 1–7 в конце, среднее по сидам": round(float(np.mean(ch)), 4), "наименьший сид": round(min(ch), 4)})
    else: put("S3", None, вид="проверка исправности")
    # точка перехода (по точечной оценке)
    X = cross_stats(runs, "cells"); put("V1", None if X is None else int(isinstance(X["v*"], float) and .9 < X["v*"] <= 1), **{"v* против cells (8 задач)": X})
    xs, xw = cross_stats(runs, "cells", PARTNER["партнёр силён"]), cross_stats(runs, "cells", PARTNER["партнёр слаб"])
    put("V2", None if xs is None or xw is None else int(num(xs["v*"]) > num(xw["v*"])), **{"v*, партнёр силён": xs, "v*, партнёр слаб": xw})
    Y = cross_stats(runs, "talk"); put("V3", None if Y is None else int(isinstance(Y["v*"], float) and .5 < Y["v*"] <= .75), **{"v* против talk (8 задач)": Y})
    # сравнения ветвей
    sign("C1", "grow100", "cells", ">"); sign("C2", "cells", "talk", ">"); sign("C3", "cells", "cellscut", ">=", .2); sign("C4", "talk", "cut", ">=", .1)
    sign("G1", "grow100", "growr100", ">"); sign("G2", "grow100", "growr100", ">", step=EARLY); sign("G3", "grow100", "scratch", ">")
    sign("G4", "grow100", "scratch", ">", step=EARLY); sign("G5", "grow100", "see100", ">"); sign("G6", "cells", "scratchcells", ">")
    sign("G7", "cells", "scratchcells", ">", step=EARLY)
    # S4 — бывшее F1: после пилота (сид 12: забывание grow100 0,76) — проверка исправности, не в калибровку
    if full(runs, ["grow100"]): f = paired_t([val(runs["grow100"][s], "forget") for s in SEEDS]); put("S4", decide(f, ">=", .1), вид="проверка исправности", **{"забывание grow100 (старые 1–7: конец детства − конец уроков)": f})
    else: put("S4", None, вид="проверка исправности")
    sign("F2", "cells", "grow100", ">", key="old_in")
    if ceil is not None and full(runs, ["grow75", "grow100"]):
        g = paired_t([(ceil_of(ceil, .75) - val(runs["grow75"][s])) - (1 - val(runs["grow100"][s])) for s in SEEDS])
        put("N1", decide(g, ">"), **{"(потолок 0,75 − grow75) − (1 − grow100)": g, "потолок при 0,75": round(ceil_of(ceil, .75), 4)})
    else: put("N1", None, почему="нет потолка или сидов")
    if lock: E["замок"] = {"почему": "отпечатки детства у сида расходятся — все исходы None", "где": c["детство расходится (ветвь, сид)"]}
    if not final_ok: E["шаги"] = {"почему": f"последняя точка не {FINAL} — все исходы None"}
    return E


def main(argv):
    global FINAL, EARLY, SEEDS
    opts = {}
    for k in ("--json", "--ceiling", "--final", "--early", "--seeds"):
        if k in argv: i = argv.index(k); opts[k] = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    FINAL = int(opts.get("--final", FINAL)); EARLY = int(opts.get("--early", EARLY))
    if "--seeds" in opts: SEEDS = [int(x) for x in opts["--seeds"].split(",")]; print("сиды не 0–11 — только сухой прогон цепочки:", SEEDS)
    ceil = json.load(open(opts["--ceiling"])) if "--ceiling" in opts else None
    runs = load(argv); guess = guess_in(); T = table(runs, guess); C = checks(runs); E = expectations(runs, ceil)
    X = {p: cross_stats(runs, p) for p in ("cells", "talk", "cellscut", "cut", "scratchcells")}
    for name, k in (("talk, общий ответ пары", "new_in_joint"), ("talk, ответ A", "new_in_A")):
        X[name] = cross_stats(runs, "talk", pkey=k) if full(runs, ["talk"]) and k in runs["talk"][SEEDS[0]]["curve"][-1] else None
    XG = {f"{g} против {p}": cross_stats(runs, p, ts) for g, ts in {**TYPES, **PARTNER}.items() for p in ("cells", "talk")}
    XT = {}
    for p in ("cells", "talk"):
        if full(runs, [a for a, _ in GROWV] + [p]):
            for j in ALL8:
                above = mean(runs, p, tasks=[j]) - guess[j] >= .05
                XT[f"{next(iter(runs[p].values()))['new'][j]} против {p}"] = cross_stats(runs, p, [j], B=500)["v*"] if above else "партнёр на уровне угадывания"
    FV = {a: full_vis(runs, a) for a, v in GROWV if 0 < v < 1}
    CE = None
    if ceil is not None:
        CE = {"потолок по v (8 задач)": {v: round(ceil_of(ceil, v), 4) for v in ceil["v"]},
              "потолок по типам": {g: {v: round(ceil_of(ceil, v, ts), 4) for v in ceil["v"]} for g, ts in {**TYPES, **PARTNER}.items()}}
        if full(runs, [a for a, _ in GROWV]):
            CE["доля потолка у роста"] = {a: round(mean(runs, a) / ceil_of(ceil, v), 4) for a, v in GROWV}
            gap1 = lambda ss: float(np.mean([1 - val(runs["grow100"][s]) for s in ss]))
            CE["нулевая точка перехода против cells (рост теряет до потолка столько же, сколько при v = 1)"] = cross_stats(
                runs, "cells", shift=lambda v, ss: ceil_of(ceil, v) - gap1(ss) - float(np.mean([val(runs[dict((w, a) for a, w in GROWV)[v]][s]) for s in ss])))
    print(f"угадывание (длины 1–7, по задачам): " + " ".join(f"{g:.3f}" for g in guess))
    print("ветвь         n  v     парам   new_in  new_ood  ранние  auc     скор90   old_in  забыв.  | части")
    for a, r in T.items():
        parts = ", ".join(f"{k[7:]} {r[k]:.3f}" for k in ("new_in_A", "new_in_B", "new_in_mute", "new_in_cut", "new_in_joint") if k in r)
        print(f'{a:12s} {r["n"]:2d} {r["v"]:.2f} {r["params"]:6d}  {r["new_in"]:.4f}  {r["new_ood"]:.4f}  {r["new_in_early"] if r["new_in_early"] is not None else float("nan"):.4f}  {r["auc"]:.4f}  '
              f'{r["speed90"] or 0:6d}  {r["old_in"]:.4f}  ' + (f'{r["forget"]:+.4f}' if "forget" in r else "   —   ") + "  | " + parts)
        print("              по типам: " + ", ".join(f"{g} {r[g]:.3f}" for g in list(TYPES) + list(PARTNER)))
    print("проверки:", json.dumps({k: v for k, v in C.items() if k != "сидов по ветвям"}, ensure_ascii=False))
    print("точка перехода (8 задач):", json.dumps(X, ensure_ascii=False))
    print("точка перехода по типам:", json.dumps(XG, ensure_ascii=False))
    print("точка перехода по задачам:", json.dumps(XT, ensure_ascii=False))
    print("рост на примерах с полной видимостью b:", json.dumps(FV, ensure_ascii=False))
    if CE: print("потолок по информации:", json.dumps(CE, ensure_ascii=False))
    for k, v in E.items(): print(k, json.dumps(v, ensure_ascii=False))
    cal = [v["исход"] for k, v in E.items() if v.get("вид") != "проверка исправности" and "исход" in v]
    print(f"ожиданий для калибровки {len(cal)}: решено {sum(x is not None for x in cal)}, сбылось {sum(x == 1 for x in cal)}, не сбылось {sum(x == 0 for x in cal)}")
    if "--json" in opts:
        json.dump({"table": T, "checks": C, "crossover": X, "crossover_types": XG, "crossover_tasks": XT, "full_vis": FV, "ceiling": CE, "expectations": E,
                   "final": FINAL, "early": EARLY, "guess": guess}, open(opts["--json"], "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушки с известным ответом: рост g(v) = 0,5 + 0,45·v, cells 0,9 → v* = 0,8889; talk 0,6 → v* = 0,2222; шум сидов ±0,01."""
    import tempfile
    global FINAL, EARLY
    FINAL, EARLY = 300000, 30000
    r = np.random.default_rng(1); tmp = tempfile.mkdtemp()
    base = {"grow100": .95, "growr100": .93, "see100": .9, "cells": .9, "cellscut": .5, "talk": .6, "cut": .4, "scratch": .92, "scratchcells": .9, **{a: .5 + .45 * v for a, v in GROWV}}
    for a, m in base.items():
        for s in SEEDS + [12]:
            e = r.normal(0, .01) + (.03 * (-1) ** s if a == "scratchcells" else 0.); child = [{"step": 100000, "train_acc": .9, "old_in": [.9] * 8, "old_ood": [.5] * 8}]
            curve = []
            for st in range(0, 300001, 10000):
                c = {"step": st, "new_in": [(m + e) * min(1, .2 + st / 150000)] * 8, "new_ood": [m / 2] * 8, "old_in": [.9] * 8 if st == 0 else [.7 if a.startswith("grow") else .8] * 8,
                     "old_ood": [.5] * 8 if st == 0 else [.4] * 8, "new_len": [[(m + e + .01 * (t - 3)) * min(1, .2 + st / 150000) for t in range(7)] for _ in range(8)]}
                if a in ("talk", "cut"): c["new_in_joint"] = [m + .05] * 8
                if a.startswith("grow") and 0 < dict(GROWV).get(a, 1) < 1: c["new_len_full"] = [[[5 * (t + 1), 10 * (t + 1)] for t in range(7)] for _ in range(8)]
                curve.append(c)
            d = {"arm": a, "seed": s, "v": dict(GROWV).get(a, 1.), "steps1": 0 if a.startswith("scratch") else 100000, "steps2": 300000, "params": 42000,
                 "child_sha": None if a.startswith("scratch") else f"x{s}", "preserve": None if a.startswith("scratch") else {"maxdp": .1 if a == "growr100" else 0., "flips": 5 if a == "growr100" else 0},
                 "reps": 16, "cpu": "заглушка", "new": [f"t{j}" for j in range(8)], "child": [] if a.startswith("scratch") else child, "curve": curve}
            json.dump(d, open(os.path.join(tmp, f"{a}_s{s}.json"), "w"))
    runs = load([tmp]); good = True
    def chk(c, msg):
        nonlocal good; good &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + msg)
    chk(all(sorted(r_) == SEEDS for r_ in runs.values()), "сид 12 (пилот) отброшен при загрузке")
    x = cross_stats(runs, "cells"); y = cross_stats(runs, "talk")
    chk(abs(x["v*"] - .8889) < .01 and abs(y["v*"] - .2222) < .02, f"точка перехода на заглушке: cells {x['v*']} (ждём 0,8889), talk {y['v*']} (ждём 0,2222)")
    chk(crossover({0: .5, .5: .6, 1: .7}, .8) == "выше 1" and crossover({0: .9, .5: .95, 1: .99}, .8) == "ниже 0" and crossover({0: .9, .5: .7, 1: .95}, .8) == .7,
        "крайние случаи: «выше 1», «ниже 0», немонотонная кривая — от v = 1 вниз")
    chk(decide([.1, .05, .15], ">") == 1 and decide([.1, -.01, .2], ">") is None and decide([-.1, -.2, -.05], ">") == 0 and decide([.25, .21, .3], ">=", .2) == 1
        and decide([.25, .19, .3], ">=", .2) is None and decide([-.1, -.2, -.05], "<") == 1 and decide([.1, .05, .2], "<") == 0, "исход из трёх значений по интервалу")
    ceil = {"v": [0., .5, .75, .9, .95, 1.], "ceiling": {str(v): {"task": [.4 + .6 * v] * 8} for v in (0., .5, .75, .9, .95, 1.)}}
    E = expectations(runs, ceil)
    want = {"S1": 1, "S2": 1, "S3": 1, "V1": 0, "V2": 0, "V3": 0, "C1": 1, "C2": 1, "C3": 1, "C4": 1, "G1": 1, "G2": 1, "G3": 1, "G4": 1, "G5": 1,
            "G6": None, "G7": None, "S4": 1, "F2": 1, "N1": 0}
    got = {k: v["исход"] for k, v in E.items()}
    chk(got == want, "ожидания на заглушке: " + " ".join(f"{k}={v}" for k, v in got.items()))
    fv = full_vis(runs, "grow50"); g100 = float(np.mean([runs["grow100"][s]["curve"][-1]["new_in"][0] for s in SEEDS])) + .01
    chk(fv is not None and fv["на полной видимости"] == .5 and abs(fv["grow100 на тех же примерах"] - g100) < 1e-4,
        f"полная видимость на заглушке: {fv['на полной видимости'] if fv else None} (ждём 0,5), grow100 с весами примеров {fv['grow100 на тех же примерах'] if fv else None} (ждём {g100:.4f}, без весов было бы на 0,01 меньше)")
    ceil2 = {"v": ceil["v"], "ceiling": {k: {"task": [x + .1 for x in c["task"]]} for k, c in ceil["ceiling"].items()}}
    chk(expectations(runs, ceil2)["N1"]["исход"] == 1, "N1 на втором потолке (0,95 при v = 0,75): (0,95 − 0,8375) − 0,05 > 0 — исход 1")
    runs["talk"][4]["child_sha"] = "y"; E2 = expectations(runs, ceil)
    chk(all(v["исход"] is None for k, v in E2.items() if "исход" in v) and "замок" in E2, "расхождение детства у сида — все исходы None (замок)")
    runs["talk"][4]["child_sha"] = "x4"; runs["cells"][3]["preserve"] = {"maxdp": .01, "flips": 1}
    chk(expectations(runs, ceil)["S2"]["исход"] == 0, "S2 видит несохранённую функцию")
    FINAL = 400000; chk(all(v["исход"] is None for v in expectations(runs, ceil).values() if "исход" in v), "последняя точка не та — исходы None"); FINAL = 300000
    del runs["cells"][5]; chk(expectations(runs, ceil)["C1"]["исход"] is None and cross_stats(runs, "cells") is None, "нет сида — исход None, точки перехода нет")
    print("ИТОГ:", "самопроверка прошла" if good else "ЕСТЬ ПРОВАЛЫ"); return good


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
