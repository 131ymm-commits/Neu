"""Сводка SOCIAL-2 — лестница уровней (kid/levels.py; устройство и ожидания — docs/2026-12-14_kid_social.md, раздел «SOCIAL-2»).
python3 kid/levels_read.py <папки с {ветвь}_{бюджет}_s{сид}.json ...> [--wave1 gha_out] [--json out.json]   |   --selftest
Всё — по последней точке кривой; «точность» — средняя по 8 задачам (длины 1–7 или 10 цифр). Интервал — парный t по общим сидам
(ddof 1, t₀,₉₇₅; kid/tstat.py): все ветви сида учатся на одном потоке данных (rng [сид, 1]), поэтому пара по сиду честная.
Вердикты L1–L10 записаны до проверки кода (коммит 4e1b7c34), L11–L16 — после неё, до запуска. Вердикт считается, только если у каждой
ветви, которую он сравнивает, есть все 12 сидов (0–11); иначе исход None (по проверке кода: прежде сводка брала только имеющиеся ветви).
--wave1 — папка с gha_out/ksoc_* первой волны (talk10, solo, cut10, clone10): повтор бит в бит (L10) и clone при M против clone10 (L15)."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = ["solo", "talk", "cut", "clone", "cells", "cellsd", "cellscut", "cellsh", "swarm", "swarm10"]; BUDGETS = ["S", "M", "L"]
FIVE = ["talk", "clone", "cells", "cellsd", "swarm"]; CELLS = ["cells", "cellsd"]; SOC = ["talk", "clone", "swarm"]; SEEDS = list(range(12))


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f))
            if "budget" in d: runs.setdefault((d["arm"], d["budget"]), {})[d["seed"]] = d
    return runs


def val(d, key):
    c = d["curve"][-1]
    if key == "drop": return float(np.mean(c["in"]) - np.mean(c["in_loss"]))             # потеря одного члена: насколько падает точность
    if key == "vote": return float(np.mean(c["in"]) - np.mean(c["in_ant"]))              # рой против своей средней особи
    if key == "vote_mute": return float(np.mean(c["in_mute"]) - np.mean(c["in_ant_mute"]))  # то же без связи: чистый эффект ансамбля
    if key == "joint": return float(np.mean(c["in_joint"]) - np.mean(c["in"]))          # общий ответ пары на проверке − её обычный ответ
    if key == "mute": return float(np.mean(c["in"]) - np.mean(c["in_mute"]))            # опора на канал: обычный ответ − с заглушённым каналом
    return float(np.mean(c[key]))


def speed(d, guess, frac=.9):
    """Шаг, на котором прирост над угадыванием (длины 1–7) впервые достиг frac от итогового; None, если итог не выше угадывания.
    По проверке кода: доля от самого итога награждала слабые ветви (cut10 первой волны — 90 % итога уже на первой точке)."""
    fin = np.mean(d["curve"][-1]["in"]) - guess
    if fin <= 0: return None
    return next(c["step"] for c in d["curve"] if np.mean(c["in"]) - guess >= frac * fin)


def full(runs, arms, b): return all(set(SEEDS) <= set(runs.get((a, b), {})) for a in arms)
def mean(runs, arm, b, key="in"): return float(np.mean([val(runs[(arm, b)][s], key) for s in SEEDS]))
def diff(runs, x, y, b, key="in", key_y=None):
    """x − y при бюджете b по сидам 0–11: [среднее, нижняя, верхняя] парного t; None, если у какой-то ветви нет всех сидов."""
    if not full(runs, [x, y], b): return None
    return paired_t([val(runs[(x, b)][s], key) - val(runs[(y, b)][s], key_y or key) for s in SEEDS])
def best(runs, arms, b): v = {a: mean(runs, a, b) for a in arms}; a = max(v, key=v.get); return a, v[a]


def table(runs, guess):
    out = {}
    for b in BUDGETS:
        for a in ARMS:
            r = runs.get((a, b))
            if not r: continue
            d0 = next(iter(r.values())); row = {"n": len(r), "H": d0["H"], "params": d0["params"], "mults": d0["mults_per_step"], "steps": d0["steps"]}
            for k in ("in", "ood", "in_ant", "in_joint", "in_loss", "ood_loss", "in_mute", "in_ant_mute", "drop", "vote", "vote_mute", "joint", "mute"):
                try: row[k] = round(float(np.mean([val(d, k) for d in r.values()])), 4)
                except KeyError: pass
            sp = [speed(d, guess) for d in r.values()]; sp = [x for x in sp if x is not None]
            row["speed90"] = int(np.median(sp)) if sp else None; row["speed_n"] = len(sp)
            row["by_task_in"] = [round(float(v), 4) for v in np.mean([d["curve"][-1]["in"] for d in r.values()], 0)]
            out[f"{a}_{b}"] = row
    return out


def verdicts(runs, wave1=None):
    V = {}; ok = lambda c: int(bool(c))
    # L1 solo лучше всех пяти при каждом бюджете
    if all(full(runs, ["solo"] + FIVE, b) for b in BUDGETS):
        det = {}
        for b in BUDGETS:
            a, m = best(runs, FIVE, b); s = mean(runs, "solo", b); det[b] = {"solo": round(s, 4), "лучшая другая": a, "её точность": round(m, 4), "solo − она": diff(runs, "solo", a, b)}
        V["L1"] = {"исход": ok(all(v["solo"] > v["её точность"] for v in det.values())), "по бюджетам": det}
    else: V["L1"] = {"исход": None, "почему": "не у всех ветвей 12 сидов"}
    if all(full(runs, CELLS + SOC, b) for b in BUDGETS):
        det = {}
        for b in BUDGETS:
            c, mc = best(runs, CELLS, b); s, ms = best(runs, SOC, b)
            det[b] = {"лучшие клетки": c, "их точность": round(mc, 4), "лучший другой социум": s, "его точность": round(ms, 4), "разность": diff(runs, c, s, b)}
        V["L2"] = {"исход": ok(all(v["их точность"] > v["его точность"] for v in det.values())), "по бюджетам": det}
    else: V["L2"] = {"исход": None, "почему": "не у всех ветвей 12 сидов"}
    x = diff(runs, "cellsd", "talk", "M"); V["L3"] = {"исход": None if x is None else ok(x[0] >= .15 and x[1] > 0), "cellsd − talk, M": x}
    x = diff(runs, "cells", "cellsd", "M"); V["L4"] = {"исход": None if x is None else ok(x[0] > 0), "cells − cellsd, M": x}
    if full(runs, ["solo"] + CELLS, "S") and full(runs, ["solo"] + CELLS, "L"):
        gap = {}
        for b in ("S", "L"):
            c, mc = best(runs, CELLS, b); s = mean(runs, "solo", b)
            gap[b] = {"solo − лучшие клетки": round(s - mc, 4), "клетки": c, "разность": diff(runs, "solo", c, b),
                      "ошибка клеток / ошибка solo": round((1 - mc) / (1 - s), 4) if s < 1 else None}
        V["L5"] = {"исход": ok(gap["L"]["solo − лучшие клетки"] < gap["S"]["solo − лучшие клетки"]), "разрыв": gap}
        V["L12"] = {"исход": ok(np.sign(gap["S"]["solo − лучшие клетки"]) != np.sign(gap["L"]["solo − лучшие клетки"])), "разрыв": gap}
    else: V["L5"] = V["L12"] = {"исход": None, "почему": "не у всех ветвей 12 сидов"}
    x = diff(runs, "swarm", "talk", "M"); V["L6"] = {"исход": None if x is None else ok(x[0] < 0), "swarm − talk, M": x}
    if all(full(runs, ["swarm"], b) for b in BUDGETS):
        vg = {b: paired_t([val(runs[("swarm", b)][s], "vote") for s in SEEDS]) for b in BUDGETS}
        vm = {b: paired_t([val(runs[("swarm", b)][s], "vote_mute") for s in SEEDS]) for b in BUDGETS}
        V["L7"] = {"исход": ok(all(v[0] > 0 for v in vg.values())), "рой − средний муравей": vg, "то же без связи (эффект ансамбля; добавлено до запуска)": vm}
    else: V["L7"] = {"исход": None, "почему": "не у всех бюджетов 12 сидов роя"}
    if full(runs, ["swarm", "talk", "cells"], "M"):
        dr = {a: round(mean(runs, a, "M", "drop"), 4) for a in ("swarm", "talk", "cells")}
        V["L8"] = {"исход": ok(dr["swarm"] < dr["talk"] and dr["swarm"] < dr["cells"]), "падение при потере члена, M": dr,
                   "swarm − talk": diff(runs, "swarm", "talk", "M", "drop"), "swarm − cells": diff(runs, "swarm", "cells", "M", "drop"),
                   "пометка": "по построению: в рое каждое число видят 4 муравья, в паре и у клеток — один член (проверка кода до запуска)"}
    else: V["L8"] = {"исход": None, "почему": "не у всех ветвей 12 сидов"}
    x = diff(runs, "clone", "talk", "M"); V["L9"] = {"исход": None if x is None else ok(abs(x[0]) <= .03), "clone − talk, M": x}
    V["L10"] = repeat_check(runs, wave1) if wave1 else {"исход": None, "почему": "папка первой волны не дана"}
    # добавлены после проверки кода, до запуска
    if full(runs, ["cellsd", "cellscut", "talk", "cut"], "M"):
        dd = [(val(runs[("cellsd", "M")][s], "in") - val(runs[("cellscut", "M")][s], "in")) - (val(runs[("talk", "M")][s], "in") - val(runs[("cut", "M")][s], "in")) for s in SEEDS]
        x = paired_t(dd); V["L11"] = {"исход": ok(x[0] > 0 and x[1] > 0), "(cellsd − cellscut) − (talk − cut), M": x,
                                       "cellsd − cellscut": diff(runs, "cellsd", "cellscut", "M"), "talk − cut": diff(runs, "talk", "cut", "M")}
    else: V["L11"] = {"исход": None, "почему": "не у всех ветвей 12 сидов"}
    x = diff(runs, "swarm10", "talk", "M"); V["L13"] = {"исход": None if x is None else ok(x[0] < 0), "swarm10 − talk, M": x}
    x = diff(runs, "swarm10", "swarm", "M"); V["L14"] = {"исход": None if x is None else ok(x[0] > 0 and x[1] > 0), "swarm10 − swarm, M": x}
    V["L15"] = clone_size(runs, wave1) if wave1 else {"исход": None, "почему": "папка первой волны не дана"}
    x = diff(runs, "cellsh", "cellsd", "M"); V["L16"] = {"исход": None if x is None else ok(abs(x[0]) <= .03), "cellsh − cellsd, M": x}
    return V


def _w1(root, arm, s):
    f = os.path.join(root, f"ksoc_{arm}", f"{arm}_s{s}.json"); return json.load(open(f))["curve"] if os.path.exists(f) else None


def repeat_check(runs, root):
    """L10 (как записано): talk и solo при M на сидах 0–11 — бит в бит как talk10 и solo первой волны (все точки: step, in, ood, train_acc).
    Добавлено до запуска (вне исхода L10): cut при M = cut10; потеря члена у talk при M = in_cut, ood_cut talk10 в последней точке."""
    res = {}; same = lambda w, m: w is not None and len(w) == len(m) and all(w[i][q] == m[i][q] for i in range(len(w)) for q in ("step", "in", "ood", "train_acc"))
    for arm, w1 in (("talk", "talk10"), ("solo", "solo"), ("cut", "cut10")):
        mine = runs.get((arm, "M"), {}); res[arm] = {"нет": [s for s in SEEDS if s not in mine or _w1(root, w1, s) is None],
                                                     "расходятся": [s for s in SEEDS if s in mine and _w1(root, w1, s) is not None and not same(_w1(root, w1, s), mine[s]["curve"])]}
    mine = runs.get(("talk", "M"), {})
    res["потеря talk = in_cut"] = {"расходятся": [s for s in SEEDS if s in mine and _w1(root, "talk10", s) is not None and not (
        _w1(root, "talk10", s)[-1]["in_cut"] == mine[s]["curve"][-1].get("in_loss") and _w1(root, "talk10", s)[-1]["ood_cut"] == mine[s]["curve"][-1].get("ood_loss"))]}
    good = lambda k: not res[k]["нет"] and not res[k]["расходятся"]
    return {"исход": int(good("talk") and good("solo")), "добавлено до запуска: исход": int(good("cut") and not res["потеря talk = in_cut"]["расходятся"]), **res}


def clone_size(runs, root):
    """L15: clone при M (H 97, весь бюджет) − clone10 первой волны (H 64, те же сиды и данные): 95-процентный парный t внутри [−0,03; +0,03]."""
    mine = runs.get(("clone", "M"), {})
    if not set(SEEDS) <= set(mine) or any(_w1(root, "clone10", s) is None for s in SEEDS): return {"исход": None, "почему": "нет всех 12 сидов"}
    x = paired_t([val(mine[s], "in") - float(np.mean(_w1(root, "clone10", s)[-1]["in"])) for s in SEEDS])
    return {"исход": int(x[1] >= -.03 and x[2] <= .03), "clone(M) − clone10": x}


def guess_in():
    import social_read
    return float(np.mean(social_read.base_rates()["in"]))


def main(argv):
    js = argv[argv.index("--json") + 1] if "--json" in argv else None; w1 = argv[argv.index("--wave1") + 1] if "--wave1" in argv else None
    skip = {i for f in ("--json", "--wave1") if f in argv for i in (argv.index(f), argv.index(f) + 1)}
    runs = load([a for i, a in enumerate(argv) if i not in skip]); g = guess_in(); T = table(runs, g); V = verdicts(runs, w1)
    print(f"Точность на длинах 1–7 (средняя по 8 задачам и сидам), 10 цифр; угадывание (длины 1–7) {g:.4f}")
    print(f"{'ветвь':9s} {'бюдж':4s} {'n':>3s} {'H':>4s} {'парам':>7s} {'умнож':>7s} {'1–7':>7s} {'10 цифр':>8s} {'потеря':>7s} {'общий':>7s} {'глуш':>7s} {'рой−ос':>7s} {'без св.':>7s} {'90 %':>7s}")
    for b in BUDGETS:
        for a in ARMS:
            r = T.get(f"{a}_{b}"); f = lambda k: f"{r[k]:7.4f}" if k in r else "      —"
            if r: print(f"{a:9s} {b:4s} {r['n']:3d} {r['H']:4d} {r['params']:7d} {r['mults']:7d} {r['in']:7.4f} {r['ood']:8.4f} {f('drop')} {f('joint')} {f('mute')} {f('vote')} {f('vote_mute')} {str(r['speed90']):>7s}")
    print("  потеря — падение при потере члена; общий — общий ответ пары на проверке − обычный; глуш — обычный − с заглушённым каналом (клетки, рой);")
    print("  рой−ос — рой − средний муравей; без св. — то же при заглушённой связи; 90 % — медиана шага до 90 % прироста над угадыванием")
    print("\nРазности при каждом бюджете (парный t по сидам 0–11):")
    C = {}
    for b in BUDGETS:
        for a in ARMS[1:]:
            for key in ("in", "ood"):
                x = diff(runs, a, "solo", b, key)
                if x: C[f"{a} − solo, {b}, {key}"] = x
        for a, y in (("cells", "talk"), ("cellsd", "talk"), ("cellsd", "cellscut"), ("talk", "cut"), ("swarm", "talk"), ("swarm10", "talk"),
                     ("swarm10", "swarm"), ("clone", "talk"), ("cells", "cellsd"), ("cellsh", "cellsd"), ("cellscut", "cut")):
            x = diff(runs, a, y, b)
            if x: C[f"{a} − {y}, {b}, in"] = x
    for k, x in C.items(): print(f"  {k:32s} {x[0]:+.4f} [{x[1]:+.4f}; {x[2]:+.4f}]")
    print("\nВердикты (L1–L10 — как записано до проверки кода; L11–L16 — после неё, до запуска):")
    for k in sorted(V, key=lambda q: int(q[1:])): print(f"  {k}: исход {V[k]['исход']}  " + json.dumps({q: w for q, w in V[k].items() if q != "исход"}, ensure_ascii=False))
    if js: json.dump({"guess_in": g, "table": T, "contrasts": C, "verdicts": V}, open(js, "w"), ensure_ascii=False, indent=1)


def selftest():
    """Заглушка с известными числами: исходы считаются из её же чисел; пропавшая ветвь даёт None; L10 ловит расхождение; L15 — интервал."""
    import tempfile
    rng = np.random.default_rng(0)
    base = {"solo": .95, "talk": .68, "cut": .39, "clone": .69, "cells": .90, "cellsd": .85, "cellscut": .48, "cellsh": .84, "swarm": .50, "swarm10": .60}
    shift = {"S": -.10, "M": 0., "L": .03}; drop = {"talk": .30, "cut": 0., "clone": .30, "cells": .40, "cellsd": .35, "cellscut": .1, "cellsh": .35, "swarm": .02, "swarm10": .02}
    with tempfile.TemporaryDirectory() as d:
        for a in ARMS:
            for b in BUDGETS:
                for s in SEEDS:
                    m = base[a] + shift[b] + (.04 if a == "solo" and b == "S" else 0) + rng.normal(0, .01); ins = [m] * 8
                    c = {"step": 300000, "train_acc": m, "in": ins, "ood": [m - .05] * 8}
                    if a != "solo": c.update(in_loss=[m - drop[a]] * 8, ood_loss=[m - drop[a] - .05] * 8)
                    if a in ("talk", "cut", "clone"): c.update(in_joint=[m + .02] * 8, ood_joint=[m] * 8)
                    if a.startswith("cells"): c.update(in_mute=[m - .3] * 8, ood_mute=[m - .3] * 8)
                    if a.startswith("swarm"): c.update(in_ant=[m - .07] * 8, ood_ant=[m - .1] * 8, in_mute=[m - .2] * 8, in_ant_mute=[m - .25] * 8)
                    early = {"step": 10000, "train_acc": m / 2, "in": [.3576 + .5 * (m - .3576)] * 8, "ood": [m * .4] * 8}
                    json.dump({"arm": a, "budget": b, "seed": s, "steps": 300000, "H": 10, "params": 1, "mults_per_step": 1, "curve": [early, c]},
                              open(os.path.join(d, f"{a}_{b}_s{s}.json"), "w"))
        runs = load([d]); root = os.path.join(d, "w1")
        for arm, w1 in (("talk", "talk10"), ("solo", "solo"), ("cut", "cut10"), ("clone", "clone10")):
            os.makedirs(os.path.join(root, f"ksoc_{w1}"))
            for s in SEEDS:
                cv = json.loads(json.dumps(runs[(arm, "M")][s]["curve"]))
                if arm == "talk": cv[-1].update(in_cut=cv[-1]["in_loss"], ood_cut=cv[-1]["ood_loss"])
                if arm == "clone":
                    for c in cv: c["in"] = [v - .01 for v in c["in"]]  # clone10 первой волны чуть хуже
                json.dump({"curve": cv}, open(os.path.join(root, f"ksoc_{w1}", f"{w1}_s{s}.json"), "w"))
        V = verdicts(runs, root)
        gS = base["solo"] - .10 + .04 - (base["cells"] - .10); gL = base["solo"] + .03 - (base["cells"] + .03)
        exp = {"L1": 1, "L2": 1, "L3": 1, "L4": 1, "L5": int(gL < gS), "L6": 1, "L7": 1, "L8": 1, "L9": 1, "L10": 1, "L11": 1, "L12": int(np.sign(gS) != np.sign(gL)),
               "L13": 1, "L14": 1, "L15": 1, "L16": 1}
        bad = {k: (V[k]["исход"], e) for k, e in exp.items() if V[k]["исход"] != e}; assert not bad, bad
        assert V["L10"]["добавлено до запуска: исход"] == 1
        assert abs(V["L11"]["(cellsd − cellscut) − (talk − cut), M"][0] - ((base["cellsd"] - base["cellscut"]) - (base["talk"] - base["cut"]))) < .02
        assert abs(V["L3"]["cellsd − talk, M"][0] - (base["cellsd"] - base["talk"])) < .02 and abs(V["L15"]["clone(M) − clone10"][0] - .01) < 1e-9
        assert abs(V["L8"]["падение при потере члена, M"]["swarm"] - drop["swarm"]) < 1e-9 and abs(V["L7"]["рой − средний муравей"]["M"][0] - .07) < 1e-9
        assert abs(V["L7"]["то же без связи (эффект ансамбля; добавлено до запуска)"]["M"][0] - .05) < 1e-9
        # L10 ловит расхождение в одной точке одного сида; потеря talk — тоже
        f = os.path.join(root, "ksoc_talk10", "talk10_s4.json"); w = json.load(open(f)); w["curve"][0]["in"][0] += 1e-12; w["curve"][-1]["in_cut"][0] += 1e-12; json.dump(w, open(f, "w"))
        r10 = repeat_check(runs, root); assert r10["исход"] == 0 and r10["talk"]["расходятся"] == [4] and r10["потеря talk = in_cut"]["расходятся"] == [4], r10
        # пропавшие сиды ветви: вердикты с ней — None, без неё — считаются
        del runs[("swarm", "L")][11]; V2 = verdicts(runs, root)
        assert V2["L2"]["исход"] is None and V2["L7"]["исход"] is None and V2["L1"]["исход"] is None and V2["L3"]["исход"] == 1, {k: V2[k]["исход"] for k in V2}
        # L4 с противоположным знаком; L15 — интервал шире ±0,03 даёт 0
        for s in SEEDS: runs[("cells", "M")][s]["curve"][-1]["in"] = [base["cellsd"] - .05] * 8
        assert verdicts(runs, root)["L4"]["исход"] == 0
        for s in SEEDS: runs[("clone", "M")][s]["curve"][-1]["in"] = [base["clone"] + (.08 if s % 2 else -.02)] * 8
        assert clone_size(runs, root)["исход"] == 0
        # скорость: прирост над угадыванием на ранней точке — ровно половина итогового, значит 90 % — на последней точке; итог ниже угадывания — None
        assert speed(runs[("talk", "M")][0], .3576) == 300000 and speed(runs[("talk", "M")][0], .99) is None
    print("levels_read: самопроверка на заглушке прошла (L1–L16, парный t, None при неполных сидах, повтор бит в бит, обратные знаки L4 и L15)")


if __name__ == "__main__":
    selftest() if "--selftest" in sys.argv else main(sys.argv[1:])
