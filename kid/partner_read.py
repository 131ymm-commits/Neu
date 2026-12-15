"""Сводка SOCIAL-3 — вырастить мозг или добавить партнёра (kid/partner.py; устройство и ожидания — docs/2026-12-15_kid_partner.md).
python3 kid/partner_read.py <папки с {ветвь}_s{сид}.json ...> [--json out.json]   |   --selftest
«Точность» — средняя по 8 новым задачам на длинах 1–7 (new_in) в последней точке (300 000 шагов новых уроков), если не сказано иное.
Интервал — парный t по сидам 0–11 (ddof 1, t₀,₉₇₅; kid/tstat.py): у ветвей одного сида одно детство (отпечаток child_sha) и один поток
данных новых уроков (rng [сид, 11]), поэтому пара по сиду честная. Ожидание считается, только если у каждой ветви, которую оно
сравнивает, есть все 12 сидов; иначе исход None.
Точка перехода v* — видимость b, при которой рост сравнивается с партнёром: по средним кривым grow_v (v = 0; 0,5; 0,75; 0,9; 0,95; 1)
линейная интерполяция между соседними v, идём от v = 1 вниз до первой точки, где рост проигрывает. Интервал — бутстреп сидов
(2 000 повторов, процентильный; описательно): доли повторов, где рост не догоняет и при v = 1 («выше 1») или выигрывает и при v = 0 («ниже 0»)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

GROWV = [("grow0", 0.), ("grow50", .5), ("grow75", .75), ("grow90", .9), ("grow95", .95), ("grow100", 1.)]
ARMS = [a for a, _ in GROWV] + ["growr100", "see100", "cells", "cellscut", "talk", "cut", "scratch", "scratchcells"]
PRESERVE = ["grow100", "grow95", "grow90", "grow75", "grow50", "grow0", "see100", "cells", "cellscut", "talk", "cut"]  # функция A сохраняется при сборке
SEEDS = list(range(12)); STEP2, EARLY = 300000, 30000


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f))
            if "child_sha" in d: runs.setdefault(d["arm"], {})[d["seed"]] = d
    return runs


def point(d, step=None):
    if step is None: return d["curve"][-1]
    return next((c for c in d["curve"] if c["step"] == step), None)


def val(d, key="new_in", step=None):
    """Среднее по задачам в точке; особые ключи: forget — старые 1–7 в конце детства минус в точке; auc — среднее new_in по точкам 10 000–300 000."""
    if key == "forget": return float(np.mean(d["child"][-1]["old_in"]) - np.mean(point(d, step)["old_in"]))
    if key == "auc": return float(np.mean([np.mean(c["new_in"]) for c in d["curve"] if c["step"] > 0]))
    return float(np.mean(point(d, step)[key]))


def full(runs, arms): return all(set(SEEDS) <= set(runs.get(a, {})) for a in arms)
def mean(runs, arm, key="new_in", step=None, seeds=SEEDS): return float(np.mean([val(runs[arm][s], key, step) for s in seeds]))
def diff(runs, x, y, key="new_in", step=None):
    """x − y по сидам 0–11: [среднее, нижняя, верхняя] парного t; None, если у какой-то ветви нет всех сидов."""
    if not full(runs, [x, y]): return None
    return paired_t([val(runs[x][s], key, step) - val(runs[y][s], key, step) for s in SEEDS])


def crossover(g, c):
    """g — {v: точность роста}, c — точность партнёра. От v = 1 вниз до первой v, где рост проигрывает; интерполяция с соседней сверху.
    "выше 1" — рост проигрывает уже при v = 1; "ниже 0" — рост не проигрывает и при v = 0."""
    vs = sorted(g); d = {v: g[v] - c for v in vs}
    if d[vs[-1]] < 0: return "выше 1"
    for lo, hi in zip(vs[-2::-1], vs[::-1]):
        if d[lo] < 0: return round(lo + (hi - lo) * (-d[lo]) / (d[hi] - d[lo]), 4)
    return "ниже 0"


def cross_stats(runs, partner, key="new_in", task=None, B=2000):
    arms = [a for a, _ in GROWV]
    if not full(runs, arms + [partner]): return None
    def at(arm, seeds):
        x = [runs[arm][s]["curve"][-1][key][task] if task is not None else val(runs[arm][s], key) for s in seeds]; return float(np.mean(x))
    v0 = crossover({v: at(a, SEEDS) for a, v in GROWV}, at(partner, SEEDS))
    if task is not None: return v0
    r = np.random.default_rng(0); vals = []
    for _ in range(B):
        ss = list(r.choice(SEEDS, len(SEEDS))); vals.append(crossover({v: at(a, ss) for a, v in GROWV}, at(partner, ss)))
    num = [x for x in vals if not isinstance(x, str)]
    return {"v*": v0, "бутстреп 2,5–50–97,5 %": [round(float(np.percentile(num, q)), 4) for q in (2.5, 50, 97.5)] if num else None,
            "доля «выше 1»": round(vals.count("выше 1") / B, 4), "доля «ниже 0»": round(vals.count("ниже 0") / B, 4)}


def speed(d, frac=.9):
    """Шаг, на котором new_in впервые набирает frac прироста от точки 0 до последней точки."""
    c0, cl = np.mean(d["curve"][0]["new_in"]), np.mean(d["curve"][-1]["new_in"])
    if cl <= c0: return None
    return next(c["step"] for c in d["curve"] if np.mean(c["new_in"]) - c0 >= frac * (cl - c0))


def table(runs):
    out = {}
    for a in ARMS:
        r = runs.get(a)
        if not r: continue
        d0 = next(iter(r.values())); row = {"n": len(r), "v": d0["v"], "params": d0["params"], "steps1": d0["steps1"], "steps2": d0["steps2"]}
        for k in ("new_in", "new_ood", "old_in", "old_ood", "new_in_A", "new_in_B", "new_in_mute", "new_in_cut", "new_ood_cut", "new_ood_mute"):
            if k in d0["curve"][-1]: row[k] = round(mean(runs, a, k, seeds=sorted(r)), 4)
        row["new_in_30k"] = round(float(np.mean([val(d, "new_in", EARLY) for d in r.values() if point(d, EARLY)])), 4) if any(point(d, EARLY) for d in r.values()) else None
        row["auc"] = round(mean(runs, a, "auc", seeds=sorted(r)), 4)
        if d0["child"]: row["child_old_in"] = round(float(np.mean([np.mean(d["child"][-1]["old_in"]) for d in r.values()])), 4); row["forget"] = round(mean(runs, a, "forget", seeds=sorted(r)), 4)
        sp = [speed(d) for d in r.values()]; sp = [x for x in sp if x is not None]; row["speed90"] = int(np.median(sp)) if sp else None
        row["by_task_new_in"] = [round(float(v), 4) for v in np.mean([d["curve"][-1]["new_in"] for d in r.values()], 0)]
        out[a] = row
    return out


def checks(runs):
    """Детство одно у ветвей сида; точка 0 новых уроков сохраняет функцию A (старые задачи — как в конце детства); длины прогонов."""
    sha = {}; bad_sha = []
    for a, r in runs.items():
        for s, d in r.items():
            if d["child_sha"] is None: continue
            if s in sha and sha[s] != d["child_sha"]: bad_sha.append((a, s))
            sha.setdefault(s, d["child_sha"])
    pres = [(a, s) for a in PRESERVE for s, d in runs.get(a, {}).items()
            if not (d["curve"][0]["old_in"] == d["child"][-1]["old_in"] and d["curve"][0]["old_ood"] == d["child"][-1]["old_ood"])]
    steps = sorted({(d["steps1"], d["steps2"], d["curve"][-1]["step"]) for r in runs.values() for d in r.values()})
    return {"детство расходится (ветвь, сид)": bad_sha, "функция A не сохранилась в точке 0 (ветвь, сид)": pres, "шаги (детство, уроки, последняя точка)": steps,
            "сидов по ветвям": {a: sorted(r) for a, r in runs.items()}}


def expectations(runs):
    """Ожидания E1–E19 записаны в docs/2026-12-15_kid_partner.md до запуска; исход — 1, 0 или None (нет всех сидов)."""
    E = {}; ok = lambda c: int(bool(c))
    def sign(name, x, y, rel, thr=0., key="new_in", step=None):
        dd = diff(runs, x, y, key, step)
        E[name] = {"исход": None if dd is None else ok(dd[0] > thr if rel == ">" else dd[0] < thr if rel == "<" else dd[0] >= thr), f"{x} − {y}" + (f", шаг {step}" if step else "") + (f", {key}" if key != "new_in" else ""): dd}
    sign("E1", "grow100", "cells", ">"); sign("E2", "grow0", "cells", "<"); sign("E3", "grow75", "cells", "<"); sign("E4", "grow90", "cells", "<")
    sign("E5", "grow95", "cells", "<"); sign("E6", "cells", "talk", ">"); sign("E7", "cells", "cellscut", ">=", .2); sign("E8", "talk", "cut", ">=", .1)
    sign("E9", "grow100", "growr100", ">"); sign("E10", "grow100", "growr100", ">", step=EARLY); sign("E11", "grow100", "scratch", ">")
    sign("E12", "grow100", "scratch", ">", step=EARLY); sign("E13", "grow100", "see100", ">"); sign("E14", "cells", "scratchcells", ">")
    sign("E15", "cells", "scratchcells", ">", step=EARLY)
    if full(runs, ["grow100"]):
        f = paired_t([val(runs["grow100"][s], "forget") for s in SEEDS]); E["E16"] = {"исход": ok(f[0] >= .1), "забывание grow100 (старые 1–7: конец детства − конец уроков)": f}
    else: E["E16"] = {"исход": None}
    sign("E17", "cells", "grow100", ">", key="old_in")
    c = checks(runs); have = full(runs, PRESERVE)
    E["E18"] = {"исход": ok(not c["функция A не сохранилась в точке 0 (ветвь, сид)"]) if have else None, "нарушения": c["функция A не сохранилась в точке 0 (ветвь, сид)"]}
    if full(runs, ["grow100"]):
        ch = [float(np.mean(runs["grow100"][s]["child"][-1]["old_in"])) for s in SEEDS]; E["E19"] = {"исход": ok(np.mean(ch) >= .8), "детство: старые 1–7 в конце (среднее по сидам)": round(float(np.mean(ch)), 4),
                                                                                                     "наименьший сид": round(min(ch), 4)}
    else: E["E19"] = {"исход": None}
    return E


def main(argv):
    js = None
    if "--json" in argv: i = argv.index("--json"); js = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    runs = load(argv); T = table(runs); C = checks(runs); E = expectations(runs)
    X = {p: cross_stats(runs, p) for p in ("cells", "talk", "cellscut", "cut")}
    XT = {p: [cross_stats(runs, p, task=j) for j in range(8)] for p in ("cells", "talk")} if full(runs, [a for a, _ in GROWV] + ["cells", "talk"]) else None
    XO = {p: cross_stats(runs, p, key="new_ood") for p in ("cells", "talk")}
    print("ветвь         n  v     парам   new_in  new_ood  30k     auc     скор90   old_in  забыв.  | части")
    for a, r in T.items():
        parts = ", ".join(f"{k[7:]} {r[k]:.3f}" for k in ("new_in_A", "new_in_B", "new_in_mute", "new_in_cut") if k in r)
        print(f'{a:12s} {r["n"]:2d} {r["v"]:.2f} {r["params"]:6d}  {r["new_in"]:.4f}  {r["new_ood"]:.4f}  {r["new_in_30k"] or float("nan"):.4f}  {r["auc"]:.4f}  {r["speed90"] or 0:6d}  {r["old_in"]:.4f}  '
              + (f'{r["forget"]:+.4f}' if "forget" in r else "   —   ") + "  | " + parts)
    print("проверки:", json.dumps({k: v for k, v in C.items() if k != "сидов по ветвям"}, ensure_ascii=False))
    print("точка перехода (new_in):", json.dumps(X, ensure_ascii=False))
    print("точка перехода (new_ood):", json.dumps(XO, ensure_ascii=False))
    if XT: print("по задачам (v* против cells / talk):", json.dumps({n: [XT["cells"][j], XT["talk"][j]] for j, n in enumerate(next(iter(runs["cells"].values()))["new"])}, ensure_ascii=False))
    for k, v in E.items(): print(k, json.dumps(v, ensure_ascii=False))
    done = [v["исход"] for v in E.values() if v["исход"] is not None]
    print(f"ожиданий с исходом {len(done)} из {len(E)}; сбылось {sum(done)}")
    if js: json.dump({"table": T, "checks": C, "crossover": X, "crossover_ood": XO, "crossover_by_task": XT, "expectations": E}, open(js, "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушки с известным ответом: рост g(v) = 0,5 + 0,45·v, cells 0,9 → v* = 0,8889; talk 0,6 → v* = 0,2222; шум сидов ±0,01."""
    import tempfile
    r = np.random.default_rng(1); tmp = tempfile.mkdtemp(); base = {"grow100": .95, "growr100": .93, "see100": .9, "cells": .9, "cellscut": .5, "talk": .6, "cut": .4,
                                                                    "scratch": .94, "scratchcells": .89, **{a: .5 + .45 * v for a, v in GROWV}}
    for a, m in base.items():
        for s in SEEDS:
            e = r.normal(0, .01); child = [{"step": 100000, "train_acc": .9, "old_in": [.9] * 8, "old_ood": [.5] * 8}]
            curve = [{"step": st, "new_in": [(m + e) * min(1, .2 + st / 150000)] * 8, "new_ood": [m / 2] * 8,
                      "old_in": [.9] * 8 if st == 0 else [.7 if a.startswith("grow") else .8] * 8, "old_ood": [.5] * 8 if st == 0 else [.4] * 8} for st in range(0, 300001, 10000)]
            if a == "growr100": curve[0]["old_in"] = [.3] * 8
            d = {"arm": a, "seed": s, "v": dict(GROWV).get(a, 1.), "steps1": 0 if a.startswith("scratch") else 100000, "steps2": 300000, "params": 42000,
                 "child_sha": None if a.startswith("scratch") else f"x{s}", "new": [f"t{j}" for j in range(8)], "child": [] if a.startswith("scratch") else child, "curve": curve}
            json.dump(d, open(os.path.join(tmp, f"{a}_s{s}.json"), "w"))
    runs = load([tmp]); good = True
    def chk(c, msg):
        nonlocal good; good &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + msg)
    x = cross_stats(runs, "cells"); y = cross_stats(runs, "talk")
    chk(abs(x["v*"] - .8889) < .01 and abs(y["v*"] - .2222) < .02, f"точка перехода на заглушке: cells {x['v*']} (ждём 0,8889), talk {y['v*']} (ждём 0,2222)")
    chk(crossover({0: .5, .5: .6, 1: .7}, .8) == "выше 1" and crossover({0: .9, .5: .95, 1: .99}, .8) == "ниже 0" and crossover({0: .9, .5: .7, 1: .95}, .8) == .7,
        "крайние случаи: рост не догоняет — «выше 1»; рост сильнее вслепую — «ниже 0»; немонотонная кривая — от v = 1 вниз")
    E = expectations(runs)
    want = {"E1": 1, "E2": 1, "E3": 1, "E4": 0, "E5": 0, "E6": 1, "E7": 1, "E8": 1, "E9": 1, "E10": 1, "E11": 1, "E12": 1, "E13": 1, "E14": 1, "E15": 1, "E16": 1, "E17": 1, "E18": 1, "E19": 1}
    chk({k: v["исход"] for k, v in E.items()} == want, "ожидания на заглушке: " + " ".join(f"{k}={v['исход']}" for k, v in E.items()))
    C = checks(runs); chk(C["функция A не сохранилась в точке 0 (ветвь, сид)"] == [] and C["детство расходится (ветвь, сид)"] == [], "проверки сборки на заглушке чистые")
    d = runs["cells"][3]; d["curve"][0]["old_in"] = [.89] * 8; runs["talk"][4]["child_sha"] = "y"
    C = checks(runs); chk(("cells", 3) in C["функция A не сохранилась в точке 0 (ветвь, сид)"] and ("talk", 4) in C["детство расходится (ветвь, сид)"], "порча точки 0 и отпечатка детства поймана")
    chk(expectations(runs)["E18"]["исход"] == 0, "E18 видит порчу точки 0")
    del runs["cells"][5]; chk(expectations(runs)["E1"]["исход"] is None and cross_stats(runs, "cells") is None, "нет сида — исход None, точки перехода нет")
    print("ИТОГ:", "самопроверка прошла" if good else "ЕСТЬ ПРОВАЛЫ"); return good


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
