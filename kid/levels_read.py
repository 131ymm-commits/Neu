"""Сводка SOCIAL-2 — лестница уровней (kid/levels.py; устройство и ожидания L1–L10 — docs/2026-12-14_kid_social.md, раздел «SOCIAL-2»).
python3 kid/levels_read.py <папки с {ветвь}_{бюджет}_s{сид}.json ...> [--wave1 папка_talk10 папка_solo] [--json out.json]   |   --selftest
Всё — по последней точке кривой; «точность» — средняя по 8 задачам (длины 1–7 или 10 цифр). Интервал — парный t по общим сидам
(ddof 1, t₀,₉₇₅; kid/tstat.py): все ветви сида учатся на одном потоке данных (rng [сид, 1]), поэтому пара по сиду честная.
Вердикты L1–L9 — по точкам (средним по сидам), как записано до запуска; L10 — повтор первой волны бит в бит."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = ["solo", "talk", "clone", "cells", "cellsd", "swarm"]; BUDGETS = ["S", "M", "L"]; CELLS = ["cells", "cellsd"]; SOC = ["talk", "clone", "swarm"]


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f))
            if "budget" in d: runs.setdefault((d["arm"], d["budget"]), {})[d["seed"]] = d
    return runs


def val(d, key):
    c = d["curve"][-1]
    if key == "drop": return float(np.mean(c["in"]) - np.mean(c["in_loss"]))       # потеря одного члена: насколько падает точность
    if key == "vote": return float(np.mean(c["in"]) - np.mean(c["in_ant"]))        # рой против своей средней особи
    return float(np.mean(c[key]))


def speed(d, frac=.9):
    """Шаг, на котором точность (длины 1–7) впервые достигла frac от итоговой — скорость учёбы."""
    fin = np.mean(d["curve"][-1]["in"])
    return next(c["step"] for c in d["curve"] if np.mean(c["in"]) >= frac * fin)


def seeds(runs, *ab): return sorted(set.intersection(*[set(runs.get(x, {})) for x in ab]))
def mean(runs, arm, b, key="in"): r = runs.get((arm, b)); return float(np.mean([val(d, key) for d in r.values()])) if r else None
def diff(runs, x, y, b, key="in", key_y=None):
    """x − y при бюджете b по общим сидам: [среднее, нижняя, верхняя] парного t и число сидов."""
    s = seeds(runs, (x, b), (y, b))
    if not s: return None
    d = [val(runs[(x, b)][i], key) - val(runs[(y, b)][i], key_y or key) for i in s]; return {"d": paired_t(d), "n": len(s)}


def table(runs):
    out = {}
    for b in BUDGETS:
        for a in ARMS:
            r = runs.get((a, b))
            if not r: continue
            d0 = next(iter(r.values())); row = {"n": len(r), "H": d0["H"], "params": d0["params"], "mults": d0["mults_per_step"], "steps": d0["steps"]}
            for k in ("in", "ood", "in_ant", "in_loss", "ood_loss", "drop", "vote"):
                try: row[k] = round(float(np.mean([val(d, k) for d in r.values()])), 4)
                except KeyError: pass
            row["speed90"] = int(np.median([speed(d) for d in r.values()]))
            row["by_task_in"] = [round(float(v), 4) for v in np.mean([d["curve"][-1]["in"] for d in r.values()], 0)]
            out[f"{a}_{b}"] = row
    return out


def best(runs, arms, b): v = {a: mean(runs, a, b) for a in arms if mean(runs, a, b) is not None}; return (max(v, key=v.get), max(v.values())) if v else (None, None)


def verdicts(runs, wave1=None):
    V = {}; ok = lambda c: None if c is None else int(bool(c))
    def per_budget(f):  # условие при каждом бюджете; None, если какого-то нет
        r = [f(b) for b in BUDGETS]; return None if any(x is None for x in r) else all(r)
    # L1 solo лучше всех при каждом бюджете
    det = {}
    def l1(b):
        a, m = best(runs, [x for x in ARMS if x != "solo"], b); s = mean(runs, "solo", b)
        if a is None or s is None: return None
        det[b] = {"solo": round(s, 4), "лучшая другая": a, "её точность": round(m, 4), "solo − она": diff(runs, "solo", a, b)}; return s - m > 0
    V["L1"] = {"исход": ok(per_budget(l1)), "по бюджетам": det}
    det2 = {}
    def l2(b):
        c, mc = best(runs, CELLS, b); s, ms = best(runs, SOC, b)
        if c is None or s is None: return None
        det2[b] = {"лучшие клетки": c, "их точность": round(mc, 4), "лучший другой социум": s, "его точность": round(ms, 4), "разность": diff(runs, c, s, b)}; return mc - ms > 0
    V["L2"] = {"исход": ok(per_budget(l2)), "по бюджетам": det2}
    x = diff(runs, "cellsd", "talk", "M"); V["L3"] = {"исход": None if x is None else ok(x["d"][0] >= .15 and x["d"][1] > 0), "cellsd − talk, M": x}
    x = diff(runs, "cells", "cellsd", "M"); V["L4"] = {"исход": None if x is None else ok(x["d"][0] > 0), "cells − cellsd, M": x}
    gap = {}
    for b in ("S", "L"):
        c, mc = best(runs, CELLS, b); s = mean(runs, "solo", b)
        if c is not None and s is not None: gap[b] = {"solo − лучшие клетки": round(s - mc, 4), "клетки": c, "разность": diff(runs, "solo", c, b)}
    V["L5"] = {"исход": ok(gap["L"]["solo − лучшие клетки"] < gap["S"]["solo − лучшие клетки"]) if len(gap) == 2 else None, "разрыв": gap}
    x = diff(runs, "swarm", "talk", "M"); V["L6"] = {"исход": None if x is None else ok(x["d"][0] < 0), "swarm − talk, M": x}
    vg = {b: paired_t([val(d, "vote") for d in runs[("swarm", b)].values()]) for b in BUDGETS if ("swarm", b) in runs}
    V["L7"] = {"исход": ok(all(v[0] > 0 for v in vg.values())) if len(vg) == 3 else None, "рой − средняя особь (длины 1–7)": vg}
    dr = {a: mean(runs, a, "M", "drop") if (a, "M") in runs and "in_loss" in next(iter(runs[(a, "M")].values()))["curve"][-1] else None for a in ("swarm", "talk", "cells")}
    V["L8"] = {"исход": None if None in dr.values() else ok(dr["swarm"] < dr["talk"] and dr["swarm"] < dr["cells"]),
               "падение при потере члена, M": {a: (round(v, 4) if v is not None else None) for a, v in dr.items()},
               "swarm − talk": diff(runs, "swarm", "talk", "M", "drop"), "swarm − cells": diff(runs, "swarm", "cells", "M", "drop")}
    x = diff(runs, "clone", "talk", "M"); V["L9"] = {"исход": None if x is None else ok(abs(x["d"][0]) <= .03), "clone − talk, M": x}
    V["L10"] = repeat_check(runs, wave1) if wave1 else {"исход": None, "почему": "папки первой волны не даны"}
    return V


def repeat_check(runs, wave1):
    """L10: talk и solo при бюджете M на сидах 0–11 — бит в бит как talk10 и solo первой волны (все точки кривой: in, ood, train_acc)."""
    res = {}; good = True
    for arm, w1arm, p in (("talk", "talk10", wave1[0]), ("solo", "solo", wave1[1])):
        mine = runs.get((arm, "M"), {}); diffs = []; seen = []
        for s in range(12):
            f = os.path.join(p, f"{w1arm}_s{s}.json")
            if s not in mine or not os.path.exists(f): good = False; continue
            w = json.load(open(f))["curve"]; m = mine[s]["curve"]; seen.append(s)
            same = len(w) == len(m) and all(w[i][q] == m[i][q] for i in range(len(w)) for q in ("step", "in", "ood", "train_acc"))
            if not same: diffs.append(s); good = False
        res[arm] = {"сиды": seen, "расходятся": diffs}
    return {"исход": int(good), **res}


def main(argv):
    js = argv[argv.index("--json") + 1] if "--json" in argv else None
    w1 = argv[argv.index("--wave1") + 1: argv.index("--wave1") + 3] if "--wave1" in argv else None
    skip = {i for f, k in (("--json", 1), ("--wave1", 2)) if f in argv for i in range(argv.index(f), argv.index(f) + k + 1)}
    runs = load([a for i, a in enumerate(argv) if i not in skip]); T = table(runs); V = verdicts(runs, w1)
    print("Точность на длинах 1–7 (средняя по 8 задачам и сидам), 10 цифр, падение при потере члена, рой − особь, шаг до 90 % итога")
    print(f"{'ветвь':8s} {'бюдж':4s} {'n':>3s} {'H':>4s} {'парам':>7s} {'умнож':>7s} {'1–7':>7s} {'10 цифр':>8s} {'потеря':>7s} {'рой−особь':>9s} {'90 %':>7s}")
    for b in BUDGETS:
        for a in ARMS:
            r = T.get(f"{a}_{b}")
            if r: print(f"{a:8s} {b:4s} {r['n']:3d} {r['H']:4d} {r['params']:7d} {r['mults']:7d} {r['in']:7.4f} {r['ood']:8.4f} {r.get('drop', float('nan')):7.4f} {r.get('vote', float('nan')):9.4f} {r['speed90']:7d}")
    print("\nРазности при каждом бюджете (парный t по сидам): ветвь − solo и клетки − talk")
    C = {}
    for b in BUDGETS:
        for a in ARMS[1:]:
            for key in ("in", "ood"):
                x = diff(runs, a, "solo", b, key)
                if x: C[f"{a} − solo, {b}, {key}"] = x
        for a, y in (("cells", "talk"), ("cellsd", "talk"), ("swarm", "talk"), ("clone", "talk"), ("cells", "cellsd")):
            x = diff(runs, a, y, b)
            if x: C[f"{a} − {y}, {b}, in"] = x
    for k, x in C.items(): print(f"  {k:30s} {x['d'][0]:+.4f} [{x['d'][1]:+.4f}; {x['d'][2]:+.4f}]  n {x['n']}")
    print("\nВердикты (как записано до запуска):")
    for k, v in V.items(): print(f"  {k}: исход {v['исход']}  " + json.dumps({q: w for q, w in v.items() if q != "исход"}, ensure_ascii=False))
    if js: json.dump({"table": T, "contrasts": C, "verdicts": V}, open(js, "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушка с известными числами: знаки и величины вердиктов считаются из её же чисел."""
    import tempfile
    rng = np.random.default_rng(0); base = {"solo": .95, "talk": .68, "clone": .69, "cells": .90, "cellsd": .85, "swarm": .50}
    shift = {"S": -.10, "M": 0., "L": .03}; drop = {"talk": .30, "cells": .40, "cellsd": .35, "clone": .30, "swarm": .02}
    with tempfile.TemporaryDirectory() as d:
        for a in ARMS:
            for b in BUDGETS:
                for s in range(12):
                    m = base[a] + shift[b] + (.04 if a == "solo" and b == "S" else 0) + rng.normal(0, .01); ins = [m] * 8
                    c = {"step": 300000, "train_acc": m, "in": ins, "ood": [m - .05] * 8}
                    if a != "solo": c.update(in_loss=[m - drop[a]] * 8, ood_loss=[m - drop[a] - .05] * 8)
                    if a == "swarm": c.update(in_ant=[m - .07] * 8, ood_ant=[m - .1] * 8)
                    early = {"step": 10000, "train_acc": m / 2, "in": [m * .5] * 8, "ood": [m * .4] * 8}
                    json.dump({"arm": a, "budget": b, "seed": s, "steps": 300000, "H": 10, "params": 1, "mults_per_step": 1, "curve": [early, c]},
                              open(os.path.join(d, f"{a}_{b}_s{s}.json"), "w"))
        w1t, w1s = os.path.join(d, "w1t"), os.path.join(d, "w1s"); os.makedirs(w1t); os.makedirs(w1s)
        runs = load([d])
        for s in range(12):
            for arm, w1, p in (("talk", "talk10", w1t), ("solo", "solo", w1s)): json.dump({"curve": runs[(arm, "M")][s]["curve"]}, open(os.path.join(p, f"{w1}_s{s}.json"), "w"))
        V = verdicts(runs, (w1t, w1s))
        # ожидаемое — из чисел заглушки: solo лучше всех (S: .89 против .80), клетки лучше прочих, cellsd − talk = .17, cells − cellsd = .05
        exp = {"L1": 1, "L2": 1, "L3": 1, "L4": 1, "L5": None, "L6": 1, "L7": 1, "L8": 1, "L9": 1, "L10": 1}
        gS = base["solo"] - .10 + .04 - (base["cells"] - .10); gL = base["solo"] + .03 - (base["cells"] + .03); exp["L5"] = int(gL < gS)
        bad = {k: (V[k]["исход"], e) for k, e in exp.items() if V[k]["исход"] != e}
        assert not bad, bad
        assert abs(V["L3"]["cellsd − talk, M"]["d"][0] - (base["cellsd"] - base["talk"])) < .02
        assert abs(V["L8"]["падение при потере члена, M"]["swarm"] - drop["swarm"]) < 1e-9
        assert abs(V["L7"]["рой − средняя особь (длины 1–7)"]["M"][0] - .07) < 1e-9
        # L10 ловит расхождение в одной точке одного сида
        f = os.path.join(w1t, "talk10_s4.json"); w = json.load(open(f)); w["curve"][0]["in"][0] += 1e-12; json.dump(w, open(f, "w"))
        r10 = repeat_check(runs, (w1t, w1s)); assert r10["исход"] == 0 and r10["talk"]["расходятся"] == [4], r10
        # L4 с противоположным знаком: cells хуже cellsd
        for s in range(12): runs[("cells", "M")][s]["curve"][-1]["in"] = [base["cellsd"] - .05] * 8
        assert verdicts(runs)["L4"]["исход"] == 0
        # скорость: 90 % итога достигается на последней точке, если ранняя — половина
        assert speed(runs[("talk", "M")][0]) == 300000
    print("levels_read: самопроверка на заглушке прошла (L1–L10, парный t, повтор бит в бит, обратный знак L4)")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main(sys.argv[1:])
