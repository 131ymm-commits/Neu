"""Сводка SOCIAL (разговор малышей, kid/social.py; устройство и ожидания — docs/2026-12-14_kid_social.md).
python3 kid/social_read.py <папки с {ветвь}_s{сид}.json ...> [--json out.json]   |   python3 kid/social_read.py --selftest
Всё — по последней точке кривой; «точность» — средняя по 8 задачам (длины 1–7 вместе или 10 цифр).
Интервал — точка ± 1,96·ст. откл. повторов бутстрепа по сидам (10 000 повторов; для двух ветвей сиды каждой берутся отдельно, внутри ветви — парно);
по нему записаны ожидания S1–S10. После запуска первой волны (проверка кода агентом; ERRORS № 413, урок № 402) к каждому сравнению добавлен
парный t-интервал по общим сидам (ddof 1, t₀,₉₇₅): при 12 сидах бутстреп уже 95 %. Вердикты S1–S10 — по записанному, t — рядом (пост-хок);
S11, S12 записаны по парному t до запуска своих заданий."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = ["talk10", "clone10", "talk2", "cut10", "shuffle10", "solo", "cutq10", "cut10_mi", "shuffle10_mi"]
SOLVED = 0.9  # задача «решена» сидом, если точность пары на ней ≥ 0.9
# имя, ветвь x, ключ x, ветвь y, ключ y — разность x − y; одна ветвь — парно по сидам
CONTRASTS = [
    ("S1 синергия, длины 1–7: talk10 − cut10", "talk10", "in", "cut10", "in"),
    ("S2 опора на канал: talk10 − он же с перерезанным каналом", "talk10", "in", "talk10", "in_cut"),
    ("S3 опора на смысл: talk10 − он же с речью чужого примера", "talk10", "in", "talk10", "in_shuf"),
    ("S4 клоны (общий мозг): clone10 − talk10", "clone10", "in", "talk10", "in"),
    ("S5 ширина канала: talk10 − talk2", "talk10", "in", "talk2", "in"),
    ("S6 один мозг с полным знанием: solo − talk10", "solo", "in", "talk10", "in"),
    ("S7 синергия на 10 цифрах: talk10 − cut10", "talk10", "ood", "cut10", "ood"),
    ("S9 контроль: shuffle10 − cut10", "shuffle10", "in", "cut10", "in"),
    ("опора на канал на 10 цифрах: talk10 − он же с перерезанным", "talk10", "ood", "talk10", "ood_cut"),
    ("клоны: опора на канал", "clone10", "in", "clone10", "in_cut"),
    ("оракул пары talk10 (верен хоть один) − пара", "talk10", "in_or", "talk10", "in"),
    ("один малыш по номеру (A в cut10) − пара talk10", "cut10", "in_A", "talk10", "in"),
    # добавлены после запуска первой волны, по проверке кода агентом (docs/2026-12-14_kid_social.md, «Проверка кода»)
    ("две пробы talk10: чужая речь − перерезанный канал (не мера артефакта: искажения разные; SOCIAL-01, проверка по трём линзам, № 4)", "talk10", "in_shuf", "talk10", "in_cut"),
    ("S11 шум речи в паре без канала: cut10 − cutq10", "cut10", "in", "cutq10", "in"),
    ("синергия против пары без шума речи: talk10 − cutq10", "talk10", "in", "cutq10", "in"),
    ("S12 речь о своей цифре (среднее A и B, биты): talk10 − cut10_mi", "talk10", "mi_AB", "cut10_mi", "mi_AB"),
    ("речь о своей цифре: talk10 − shuffle10_mi", "talk10", "mi_AB", "shuffle10_mi", "mi_AB"),
    ("повтор: cut10_mi − cut10 (те же сиды; ≈ 0, если раннеры считают одинаково)", "cut10_mi", "in", "cut10", "in"),
    ("повтор: shuffle10_mi − shuffle10", "shuffle10_mi", "in", "shuffle10", "in"),
]
BOOT = 10000


def load(paths):
    runs = {}
    for p in paths:
        for f in (sorted(glob.glob(os.path.join(p, "*_s*.json"))) if os.path.isdir(p) else [p]):
            d = json.load(open(f)); runs.setdefault(d["arm"], {})[d["seed"]] = d
    return runs


def seeds_of(runs, arm): return sorted(runs.get(arm, {}))
def _val(c, key):
    if key == "mi_AB": return (c["mi_A"] + c["mi_B"]) / 2
    if key == "asym_task": return float(np.mean(np.abs(np.array(c["in_A"]) - np.array(c["in_B"]))))  # разделение труда по задачам (пост-хок)
    return float(np.mean(c[key]))
def last(runs, arm, key, seeds=None): return np.array([_val(runs[arm][s]["curve"][-1], key) for s in (seeds if seeds is not None else seeds_of(runs, arm))])
def has(runs, arm, key): c = runs[arm][seeds_of(runs, arm)[0]]["curve"][-1]; return key in c or (key == "mi_AB" and "mi_A" in c) or (key == "asym_task" and "in_A" in c)


def ci(x, y=None, paired=False, seed=0):
    """Точка (среднее x или разность средних x − y) ± 1,96·ст. откл. повторов бутстрепа по сидам."""
    r = np.random.default_rng(seed); x = np.asarray(x, float); m = lambda v: v[r.integers(0, len(v), (BOOT, len(v)))].mean(1)
    if y is None: pt, reps = x.mean(), m(x)
    elif paired: dlt = x - np.asarray(y, float); pt, reps = dlt.mean(), m(dlt)
    else: y = np.asarray(y, float); pt, reps = x.mean() - y.mean(), m(x) - m(y)
    sd = float(reps.std()); return {"point": float(pt), "lo": float(pt - 1.96 * sd), "hi": float(pt + 1.96 * sd), "n": int(len(x))}


def summarize(runs):
    out = {"arms": {}, "contrasts": {}, "tasks": None, "curves": {}}
    for arm in ARMS:
        if arm not in runs: continue
        d0 = runs[arm][seeds_of(runs, arm)[0]]; keys = [k for k in d0["curve"][-1] if isinstance(d0["curve"][-1][k], list)]
        rec = {"seeds": seeds_of(runs, arm), "steps": d0["steps"], "params": d0["params"], "H_pair": d0["H_pair"], "H_solo": d0["H_solo"],
               **{k: ci(last(runs, arm, k)) for k in keys}}
        for k in ("mi_A", "mi_B"):
            if k in d0["curve"][-1]: rec[k] = ci(np.array([runs[arm][s]["curve"][-1][k] for s in seeds_of(runs, arm)]))
        if "in_A" in keys:  # разделение труда: |A − B| по сидам (asym_AB — как записано в S10: модуль разности средних по задачам; asym_task — среднее по задачам модулей, пост-хок)
            rec["asym_AB"] = ci(np.abs(last(runs, arm, "in_A") - last(runs, arm, "in_B"))); rec["asym_task"] = ci(last(runs, arm, "asym_task"))
        per_task = np.array([runs[arm][s]["curve"][-1]["in"] for s in seeds_of(runs, arm)])  # сиды × задачи
        rec["task_in"] = per_task.mean(0).tolist(); rec["task_solved"] = (per_task >= SOLVED).mean(0).tolist()
        rec["task_ood"] = np.array([runs[arm][s]["curve"][-1]["ood"] for s in seeds_of(runs, arm)]).mean(0).tolist()
        out["arms"][arm] = rec; out["tasks"] = d0["tasks"]
        steps = [c["step"] for c in d0["curve"]]
        out["curves"][arm] = {"step": steps, **{k: [float(np.mean([np.mean(runs[arm][s]["curve"][i][k]) for s in seeds_of(runs, arm)])) for i in range(len(steps))]
                                                for k in ("in", "ood", "in_cut", "in_shuf") if k in d0["curve"][-1]}}
    for name, ax, kx, ay, ky in CONTRASTS:
        if ax not in runs or ay not in runs or not has(runs, ax, kx) or not has(runs, ay, ky): continue
        if ax == ay: c = ci(last(runs, ax, kx), last(runs, ay, ky), paired=True)
        else: c = ci(last(runs, ax, kx), last(runs, ay, ky))
        common = sorted(set(seeds_of(runs, ax)) & set(seeds_of(runs, ay)))  # ERRORS № 402, 413: парный t по общим сидам
        c["t"] = paired_t(last(runs, ax, kx, common) - last(runs, ay, ky, common)); c["n_t"] = len(common)
        out["contrasts"][name] = c
    return out


def base_rates():
    """Угадывание по задаче: доля самого частого ответа на тех же мерных наборах (длины 1–7 вместе; 10 цифр)."""
    import social
    r = {"in": [], "ood": []}
    for ins, oo in social.tests():
        y = np.concatenate([s[3] for s in ins]); r["in"].append(float(np.bincount(y).max() / len(y))); r["ood"].append(float(np.bincount(oo[3]).max() / len(oo[3])))
    return r


def report(s):
    f = lambda c: f"{c['point']:+.4f} [{c['lo']:+.4f}; {c['hi']:+.4f}]"
    g = lambda c: f"{c['point']:.4f} [{c['lo']:.4f}; {c['hi']:.4f}]"
    print("Ветви (последняя точка; среднее по 8 задачам; интервал по сидам):")
    print(f"{'ветвь':10s} {'сидов':>5s} {'шагов':>7s} {'парам.':>7s}  {'длины 1–7':>26s}  {'10 цифр':>26s}")
    for arm, r in s["arms"].items():
        print(f"{arm:10s} {len(r['seeds']):5d} {r['steps']:7d} {r['params']:7d}  {g(r['in']):>26s}  {g(r['ood']):>26s}")
    for arm, r in s["arms"].items():
        extra = [f"{k} {g(r[k])}" for k in ("in_cut", "in_shuf", "in_A", "in_B", "in_or", "mi_A", "mi_B", "asym_AB", "asym_task") if k in r]
        if extra: print(f"  {arm}: " + "; ".join(extra))
    print("\nСравнения (разность x − y): бутстреп, как записано в S1–S10 | парный t по общим сидам (№ 402; S11, S12 — по нему):")
    for name, c in s["contrasts"].items(): print(f"  {name}: {f(c)} (сидов {c['n']}) | t {c['t'][0]:+.4f} [{c['t'][1]:+.4f}; {c['t'][2]:+.4f}] (сидов {c['n_t']})")
    br = s.get("base_rates")
    print("\nПо задачам — точность на длинах 1–7 (среднее по сидам) / доля сидов, решивших задачу (≥ 0.9) / точность на 10 цифрах"
          + ("; угадывание — доля самого частого ответа (1–7 / 10 цифр):" if br else ":"))
    print(f"{'задача':40s} " + (f"{'угадывание':>12s} " if br else "") + " ".join(f"{a:>17s}" for a in s["arms"]))
    for i, t in enumerate(s["tasks"] or []):
        print(f"{t[:40]:40s} " + (f"{br['in'][i]:.2f}/{br['ood'][i]:.2f}".rjust(12) + " " if br else "")
              + " ".join(f"{r['task_in'][i]:.2f}/{r['task_solved'][i]:.2f}/{r['task_ood'][i]:.2f}".rjust(17) for r in s["arms"].values()))
    print("\nКривые (среднее по сидам; длины 1–7; для talk — также перерезанный канал и чужая речь):")
    for arm, c in s["curves"].items():
        idx = sorted(set(list(range(0, len(c["step"]), max(1, len(c["step"]) // 6))) + [len(c["step"]) - 1]))
        print(f"  {arm:10s} " + "  ".join(f"{c['step'][i] // 1000}k {c['in'][i]:.3f}" + (f"/{c['in_cut'][i]:.3f}/{c['in_shuf'][i]:.3f}" if "in_cut" in c else "") for i in idx))


def selftest():
    """Заглушка с известными знаками: talk10 0,6, cut10 0,3, при перерезанном канале 0,2, solo 0,8, clone = talk; разности и интервалы — по построению."""
    import tempfile
    r = np.random.default_rng(1); c_, s_ = .2, .25; base = {"talk10": .6, "clone10": .6, "talk2": .45, "cut10": .3, "shuffle10": .3, "solo": .8}
    with tempfile.TemporaryDirectory() as d:
        for arm, mu in base.items():
            for sd in range(12):
                v = lambda m: (np.clip(m + r.normal(0, .03, 8), 0, 1)).tolist()
                pt = {"step": 1000, "train_acc": mu, "sec": 1., "in": v(mu), "ood": v(mu - .1)}
                if arm != "solo": pt.update(in_A=v(mu), in_B=v(mu), in_or=v(mu + .05), ood_cut=v(.2))
                if arm == "clone10": pt.update(in_A=[mu + .2] * 4 + [mu - .2] * 4, in_B=[mu - .2] * 4 + [mu + .2] * 4)  # разделение труда по задачам: A лучше на 0–3, B — на 4–7
                if arm in ("talk10", "clone10", "talk2"): pt.update(in_cut=v(c_), in_shuf=v(s_), mi_A=1.5, mi_B=1.5, ood_shuf=v(.2))
                json.dump({"arm": arm, "seed": sd, "steps": 1000, "params": 1, "H_pair": 64, "H_solo": 100, "tasks": [f"t{i}" for i in range(8)], "curve": [pt]},
                          open(os.path.join(d, f"{arm}_s{sd}.json"), "w"))
        s = summarize(load([d]))
    want = {"S1": base["talk10"] - base["cut10"], "S2": base["talk10"] - c_, "S3": base["talk10"] - s_, "S4": base["clone10"] - base["talk10"],
            "S5": base["talk10"] - base["talk2"], "S6": base["solo"] - base["talk10"], "S7": (base["talk10"] - .1) - (base["cut10"] - .1),
            "S9": base["shuffle10"] - base["cut10"]}  # c_, s_ — перерезанный канал и чужая речь; всё по построению заглушки, из тех же чисел (не вручную: ERRORS № 412)
    ok = True
    for name, c in s["contrasts"].items():
        k = name.split()[0]
        if k in want:
            good = c["lo"] <= want[k] <= c["hi"] and (want[k] == 0 or np.sign(c["point"]) == np.sign(want[k])) and c["hi"] - c["lo"] < .1
            ok &= good; print(("OK  " if good else "ПРОВАЛ ") + f"{name}: {c['point']:+.3f} [{c['lo']:+.3f}; {c['hi']:+.3f}], по построению {want[k]:+.2f}")
    good = all(abs(s["arms"][a]["task_solved"][0] - (base[a] >= SOLVED)) < 1e-9 for a in base) and abs(s["arms"]["talk10"]["asym_AB"]["point"]) < .05
    ok &= good; print(("OK  " if good else "ПРОВАЛ ") + "доля решённых и |A − B| по построению")
    a_ = s["arms"]["clone10"]; good = abs(a_["asym_AB"]["point"]) < 1e-9 and abs(a_["asym_task"]["point"] - .4) < 1e-9
    ok &= good; print(("OK  " if good else "ПРОВАЛ ") + f"разделение по задачам: asym_AB {a_['asym_AB']['point']:.3f} (не видит), asym_task {a_['asym_task']['point']:.3f} (по построению 0,4)")
    c1 = s["contrasts"]["S1 синергия, длины 1–7: talk10 − cut10"]; good = c1["t"][1] <= want["S1"] <= c1["t"][2] and c1["n_t"] == 12 and (c1["t"][2] - c1["t"][1]) > (c1["hi"] - c1["lo"])
    ok &= good; print(("OK  " if good else "ПРОВАЛ ") + f"парный t S1: {c1['t']} накрывает {want['S1']:+.2f}, шире бутстрепа")
    print("ИТОГ selftest:", "OK" if ok else "ПРОВАЛ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    args = sys.argv[1:]; jout = None
    if "--json" in args: i = args.index("--json"); jout = args[i + 1]; args = args[:i] + args[i + 2:]
    s = summarize(load(args)); s["base_rates"] = base_rates(); report(s)
    if jout: json.dump(s, open(jout, "w"), ensure_ascii=False, indent=1)
