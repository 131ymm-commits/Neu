"""SOCIAL-01 — повтор первой волны SOCIAL как тест (сиды 100–111; предрегистрация — docs/2026-12-14_kid_social.md, раздел «SOCIAL-01»).
python3 kid/social01_test.py <папки talk10, cut10, shuffle10, solo> [--json out.json]   |   python3 kid/social01_test.py --selftest
Мера — последняя точка (шаг 300 000), точность, средняя по 8 задачам; разности парные по сидам 100–111.
Нужны у обеих ветвей гипотезы все 12 сидов, шаг 300 000 и один и тот же список задач, иначе исход None. Прочие сиды не читаются.
  H1  синергия, длины 1–7:  talk10 − cut10 > 0,10           — односторонняя нижняя граница > 0,10;
  H1b синергия, 10 цифр:    talk10 − cut10 на 10 цифрах > 0,10;
  H2  опора на смысл:       talk10 − он же с речью чужого примера на проверке (in_shuf) > 0,10;
  H3  неспецифичность:      shuffle10 − cut10 < 0,02        — односторонняя верхняя граница < 0,02;
  H4  цена уровня:          solo − talk10 > 0,10.
Граница — среднее ∓ t(1 − α; 11)·ст. откл. (ddof 1)/√12, α = 0,05/5 = 0,01 на гипотезу (Бонферрони; общий ложный уровень серии ≤ 0,05).
Исход 1 — граница по нужную сторону порога, иначе 0. «Опровергнута» — и граница с другой стороны за порогом (для «> порога» верхняя < порога,
для «< порога» нижняя > порога): только тогда опыт даёт отрицательный вес; исход 0 без опровержения — «не решено».
Рядом — 95-процентный парный t-интервал и разбивка по 8 задачам (95 % парный t на задачу; описательно, без поправки на множественность).
«Социальный уровень установлен» — подтверждены H1, H1b, H2 и H3 (признаки 1–3, записанные до первой волны). H4 — цена уровня, отдельно.
«Уровень опровергнут» — опровергнута хоть одна из H1, H1b, H2, H3. Описательно (не в вердикте): H2 у каждого малыша talk10 (A и B) —
признак 2 говорит о взаимной зависимости, а H2 считается по средней пары."""
import json, math, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import tq
import social_read as sr

ALPHA = 0.05 / 5; SEEDS = list(range(100, 112)); STEPS = 300000
LEVEL = ("H1", "H1b", "H2", "H3")
HYP = [("H1", "синергия, длины 1–7: talk10 − cut10", ("talk10", "in"), ("cut10", "in"), +1, 0.10),
       ("H1b", "синергия, 10 цифр: talk10 − cut10", ("talk10", "ood"), ("cut10", "ood"), +1, 0.10),
       ("H2", "опора на смысл: talk10 − он же с речью чужого примера на проверке", ("talk10", "in"), ("talk10", "in_shuf"), +1, 0.10),
       ("H3", "неспецифичность: shuffle10 − cut10", ("shuffle10", "in"), ("cut10", "in"), -1, 0.02),
       ("H4", "цена уровня: solo − talk10", ("solo", "in"), ("talk10", "in"), +1, 0.10)]


def problems(runs, arm):
    """Почему ветвь не годится для вердикта (пустой список — годится): все сиды 100–111, шаг 300 000, один список задач."""
    r = runs.get(arm, {}); miss = [s for s in SEEDS if s not in r]
    if miss: return [f"{arm}: нет сидов {miss}"]
    out = []
    bad = [s for s in SEEDS if r[s].get("steps") != STEPS or r[s]["curve"][-1].get("step") != STEPS]
    if bad: out.append(f"{arm}: шаг не {STEPS} у сидов {bad}")
    if len({tuple(r[s].get("tasks") or ()) for s in SEEDS}) != 1: out.append(f"{arm}: разные списки задач у сидов")
    return out


def per_task(runs, arm, key):
    """Матрица 12 × 8: точность по задачам в последней точке, сиды 100–111 по порядку (другие сиды не читаются)."""
    return np.array([runs[arm][s]["curve"][-1][key] for s in SEEDS], float)


def ci95(d):
    """Среднее и 95-процентный парный t-интервал (ddof 1, t(0,975; n − 1)), без округления."""
    d = np.asarray(d, float); m = float(d.mean()); h = tq(.975, len(d) - 1) * float(d.std(ddof=1)) / math.sqrt(len(d))
    return [m, m - h, m + h]


def verdicts(runs):
    t = tq(1 - ALPHA, len(SEEDS) - 1); out = {"alpha_each": ALPHA, "t_quantile": t, "seeds": SEEDS, "steps": STEPS, "hyp": {}}
    for hid, name, x, y, sign, thr in HYP:
        why = problems(runs, x[0]) + (problems(runs, y[0]) if y[0] != x[0] else [])
        if not why and runs[x[0]][SEEDS[0]].get("tasks") != runs[y[0]][SEEDS[0]].get("tasks"): why = ["разные списки задач у ветвей"]
        if why: out["hyp"][hid] = {"имя": name, "исход": None, "опровергнута": None, "почему": why}; continue
        D = per_task(runs, x[0], x[1]) - per_task(runs, y[0], y[1]); d = D.mean(1); m = float(d.mean())
        h = t * float(d.std(ddof=1)) / math.sqrt(len(d)); lo, hi = m - h, m + h
        names = runs[x[0]][SEEDS[0]].get("tasks") or [f"задача {k}" for k in range(D.shape[1])]
        out["hyp"][hid] = {"имя": name, "среднее": m, "нижняя": lo, "верхняя": hi, "граница": lo if sign > 0 else hi, "порог": thr,
                           "направление": "> порога" if sign > 0 else "< порога", "исход": int(lo > thr) if sign > 0 else int(hi < thr),
                           "опровергнута": int(hi < thr) if sign > 0 else int(lo > thr), "95 % парный t": ci95(d), "сидов": len(d),
                           "по задачам": {nm: ci95(D[:, k]) for k, nm in enumerate(names)}}
    h = out["hyp"]; out["уровень установлен"] = None if any(h[k]["исход"] is None for k in LEVEL) else int(all(h[k]["исход"] for k in LEVEL))
    ref = [h[k]["опровергнута"] for k in LEVEL]; out["уровень опровергнут"] = 1 if 1 in ref else (None if None in ref else 0)
    out["H2 по малышам"] = None if problems(runs, "talk10") else \
        {w: ci95((per_task(runs, "talk10", f"in_{w}") - per_task(runs, "talk10", f"in_shuf_{w}")).mean(1)) for w in "AB"}
    for hid in ("H1", "H1b"):
        out[f"{hid}: задач с нижней 95 % границей > 0"] = None if h[hid]["исход"] is None else sum(v[1] > 0 for v in h[hid]["по задачам"].values())
    return out


def report(out):
    r4 = lambda v: [round(x, 4) for x in v]
    print(f"SOCIAL-01: α на гипотезу {ALPHA}, t(1 − α; 11) = {out['t_quantile']:.4f}; сиды 100–111, шаг {STEPS}")
    for k, v in out["hyp"].items():
        if v["исход"] is None: print(f"  {k} {v['имя']}: исход None — {'; '.join(v['почему'])}"); continue
        print(f"  {k} {v['имя']}: среднее {v['среднее']:+.4f}, граница {v['граница']:+.4f} ({v['направление']} {v['порог']}), исход {v['исход']}, "
              f"опровергнута {v['опровергнута']}; 95 % парный t {r4(v['95 % парный t'])}")
        for nm, c in v["по задачам"].items(): print(f"      {nm}: {r4(c)}")
    for hid in ("H1", "H1b"): print(f"  {hid}: задач с нижней 95 % границей > 0 —", out[f"{hid}: задач с нижней 95 % границей > 0"])
    if out["H2 по малышам"]: print("  H2 по малышам (описательно; 95 % парный t):", {w: r4(c) for w, c in out["H2 по малышам"].items()})
    print("  социальный уровень установлен (H1, H1b, H2, H3):", out["уровень установлен"], "| опровергнут:", out["уровень опровергнут"])


def main(argv):
    js = argv[argv.index("--json") + 1] if "--json" in argv else None; paths = [a for a in argv if a not in ("--json", js)]
    out = verdicts(sr.load(paths)); report(out)
    if js: json.dump(out, open(js, "w"), ensure_ascii=False, indent=1)
    return out


T975_TABLE = 2.200985  # t(0,975; 11) по таблице — для 95 % интервалов и разбивки по задачам
REG = {"H1": (("talk10", "in"), ("cut10", "in"), +1, .10), "H1b": (("talk10", "ood"), ("cut10", "ood"), +1, .10),
       "H2": (("talk10", "in"), ("talk10", "in_shuf"), +1, .10), "H3": (("shuffle10", "in"), ("cut10", "in"), -1, .02),
       "H4": (("solo", "in"), ("talk10", "in"), +1, .10)}  # переписано из таблицы PREREG, мимо HYP
T99_TABLE = 2.718079  # t(0,99; 11) по таблице (scipy.stats.t.ppf(0.99, 11) = 2,71807918…) — сверка квантиля и границ независимо от kid/tstat.py


def _spec(rng, case="base"):
    """Заглушка: матрицы 12 × 8 по ветвям и ключам; известные исходы по построению. ± — чередование по сидам (среднее чередования ровно 0)."""
    alt = np.array([1. if i % 2 else -1. for i in range(12)])[:, None] * np.ones((1, 8))
    noise = lambda sd: rng.normal(0, sd, (12, 8))
    cut_in, cut_ood = .39 + noise(.01), .30 + noise(.01)
    eff = np.full((12, 8), .30); eff[:, 4] = .01 * alt[:, 4]  # у задачи 4 (как a ≡ b mod 9) синергии нет: разность ±0,01, среднее 0
    talk_in = cut_in + eff + noise(.01); talk_ood = cut_ood + .25 + noise(.01)
    inA, inB = talk_in + .01 + noise(.005), talk_in - .01 + noise(.005)
    S = {"cut10": {"in": cut_in, "ood": cut_ood}, "talk10": {"in": talk_in, "ood": talk_ood, "in_shuf": talk_in - .31 + noise(.01),
                                                             "in_A": inA, "in_B": inB, "in_shuf_A": inA - .40 + noise(.01), "in_shuf_B": inB - .05 + noise(.01)},
         "shuffle10": {"in": cut_in + noise(.003), "ood": cut_ood + noise(.003)}, "solo": {"in": talk_in + .28 + noise(.01), "ood": talk_ood + .2}}
    if case == "edge":  # среднее за порогом, граница — нет
        S["solo"]["in"] = S["talk10"]["in"] + .105 + .02 * alt          # H4: среднее 0,105 > 0,10, нижняя граница ≈ 0,0886 < 0,10 → 0
        S["shuffle10"]["in"] = S["cut10"]["in"] + .015 + .02 * alt      # H3: среднее 0,015 < 0,02, верхняя граница ≈ 0,0314 > 0,02 → 0
    if case == "refute":
        S["talk10"]["in"] = S["cut10"]["in"] + .05 + .01 * alt          # H1: верхняя граница ≈ 0,0582 < 0,10 → опровергнута
        S["talk10"]["in_shuf"] = S["talk10"]["in"] - .31
        S["solo"]["in"] = S["talk10"]["in"] + .28 + noise(.01)
        S["shuffle10"]["in"] = S["cut10"]["in"] + .06 + .01 * alt       # H3: нижняя граница ≈ 0,0518 > 0,02 → опровергнута
    if case == "ood":  # только H1b не проходит: уровень 0 при H1, H2, H3 = 1
        S["talk10"]["ood"] = S["cut10"]["ood"] + .05 + .01 * alt
    return S


def _expect(S):
    """Ожидаемые числа — прямо из матриц заглушки, мимо json, social_read и фильтра сидов; квантиль — табличный."""
    out = {}
    for hid, (x, y, sign, thr) in REG.items():
        D = S[x[0]][x[1]] - S[y[0]][y[1]]; d = D.mean(1); m = d.mean(); h = T99_TABLE * d.std(ddof=1) / math.sqrt(12)
        c95 = lambda v: [v.mean(), v.mean() - T975_TABLE * v.std(ddof=1) / math.sqrt(12), v.mean() + T975_TABLE * v.std(ddof=1) / math.sqrt(12)]
        lo, hi = m - h, m + h
        out[hid] = {"среднее": m, "граница": lo if sign > 0 else hi, "нижняя": lo, "верхняя": hi, "порог": thr,
                    "исход": int(lo > thr) if sign > 0 else int(hi < thr), "опровергнута": int(hi < thr) if sign > 0 else int(lo > thr),
                    "t95": c95(d), "по задачам": [c95(D[:, k]) for k in range(8)],
                    "задач": int(sum((D[:, k].mean() - tq(.975, 11) * D[:, k].std(ddof=1) / math.sqrt(12)) > 0 for k in range(8)))}
    return out


def _expect_kids(S):
    """H2 у каждого малыша talk10 — прямо из матриц заглушки, табличный t(0,975; 11)."""
    c95 = lambda v: [v.mean(), v.mean() - T975_TABLE * v.std(ddof=1) / math.sqrt(12), v.mean() + T975_TABLE * v.std(ddof=1) / math.sqrt(12)]
    return {w: c95((S["talk10"][f"in_{w}"] - S["talk10"][f"in_shuf_{w}"]).mean(1)) for w in "AB"}


def _write(d, S, extra_seed=True):
    names = [f"задача {k}" for k in range(8)]
    for a, keys in S.items():
        for i, s in enumerate(range(100, 112)):
            early = [{"step": 10000 * (j + 1), **{k: [float(v) * (j + 1) / 30 for v in M[i]] for k, M in keys.items()}} for j in range(29)]
            c = {"step": 300000, **{k: [float(v) for v in M[i]] for k, M in keys.items()}}
            json.dump({"arm": a, "seed": s, "steps": 300000, "tasks": names, "curve": early + [c]}, open(os.path.join(d, f"{a}_s{s}.json"), "w"))
    if extra_seed:  # сид 5 (первая волна, в тест не входит) — только у talk10 и со сдвигом: если он попадёт в вердикт, числа сдвинутся или код упадёт
        c = {"step": 300000, **{k: [float(v) + .5 for v in M[0]] for k, M in S["talk10"].items()}}
        json.dump({"arm": "talk10", "seed": 5, "steps": 300000, "tasks": names, "curve": [c]}, open(os.path.join(d, "talk10_s5.json"), "w"))


def selftest():
    """Заглушки с известными числами (кривые из 30 точек, сиды и шаг — литералами). Сверяет с прямым счётом по матрицам заглушки, с табличными
    t(0,99; 11), t(0,975; 11) и с таблицей порогов PREREG (REG, мимо HYP): среднее, границы, порог, исход, «опровергнута», 95 % t, разбивку по задачам,
    H2 по малышам; плюс случаи «среднее за порогом, граница — нет», опровержения, состав «уровня», лишний сид (и через main()), шаг не 300 000,
    пропавший сид, разные списки задач. Что она ловит, проверено мутантами — kid/social01_mutants.py (ведущего и арбитра)."""
    ok = True
    def check(good, msg):
        nonlocal ok; ok &= bool(good); print(("OK  " if good else "ПРОВАЛ ") + msg)
    check(abs(tq(1 - ALPHA, 11) - T99_TABLE) < 1e-5, f"квантиль t(1 − α; 11) = {tq(1 - ALPHA, 11):.6f}, по таблице {T99_TABLE}")
    for case, want, lvl, lref in (("base", {"H1": 1, "H1b": 1, "H2": 1, "H3": 1, "H4": 1}, 1, 0), ("edge", {"H1": 1, "H1b": 1, "H2": 1, "H3": 0, "H4": 0}, 0, 0),
                                  ("refute", {"H1": 0, "H1b": 1, "H2": 1, "H3": 0, "H4": 1}, 0, 1), ("ood", {"H1": 1, "H1b": 0, "H2": 1, "H3": 1, "H4": 1}, 0, 1)):
        S = _spec(np.random.default_rng(0), case); E = _expect(S)
        with tempfile.TemporaryDirectory() as d:
            _write(d, S); out = verdicts(sr.load([d]))
            got = {k: v["исход"] for k, v in out["hyp"].items()}
            check(got == want and out["уровень установлен"] == lvl, f"{case}: исходы {got}, уровень {out['уровень установлен']} (ждали {want}, {lvl})")
            dev = max(max(abs(out["hyp"][k][f] - E[k][f]) for f in ("среднее", "граница", "нижняя", "верхняя", "порог", "исход", "опровергнута")) for k in E)
            dev = max(dev, max(abs(a_ - b_) for k in E for a_, b_ in zip(out["hyp"][k]["95 % парный t"], E[k]["t95"])),
                      max(abs(a_ - b_) for k in E for got_, want_ in zip(out["hyp"][k]["по задачам"].values(), E[k]["по задачам"]) for a_, b_ in zip(got_, want_)))
            check(dev < 1e-5, f"{case}: среднее, границы, порог, исход, «опровергнута», 95 % t и разбивка — как из матриц заглушки с табличными t (наибольшее расхождение {dev:.1e})")
            K = _expect_kids(S); devk = max(abs(a_ - b_) for w in "AB" for a_, b_ in zip(out["H2 по малышам"][w], K[w]))
            check(out["уровень опровергнут"] == lref and devk < 1e-5, f"{case}: уровень опровергнут {out['уровень опровергнут']} (ждали {lref}); H2 по малышам — как из матриц ({devk:.1e})")
            if case == "base":
                ref = {k: v["опровергнута"] for k, v in out["hyp"].items()}
                check(not any(ref.values()), f"base: ничего не опровергнуто {ref}")
                n1, n1b = out["H1: задач с нижней 95 % границей > 0"], out["H1b: задач с нижней 95 % границей > 0"]
                check((n1, n1b) == (E["H1"]["задач"], E["H1b"]["задач"]) == (7, 8), f"base: разбивка по задачам — H1 {n1} из 8 (у задачи 4 эффекта нет), H1b {n1b}")
                r = subprocess.run([sys.executable, os.path.abspath(__file__), d, "--json", os.path.join(d, "o.json")], capture_output=True, text=True)
                o2 = json.load(open(os.path.join(d, "o.json"))) if r.returncode == 0 else None
                dev2 = max(abs(o2["hyp"][k]["граница"] - E[k]["граница"]) for k in E) if o2 else 1.
                check(o2 is not None and dev2 < 1e-5 and o2["уровень установлен"] == 1, f"main() на папке с лишним сидом 5: границы как из матриц ({dev2:.1e}), уровень 1")
            if case == "edge":
                check(out["hyp"]["H4"]["среднее"] > .10 > out["hyp"]["H4"]["граница"] and out["hyp"]["H3"]["среднее"] < .02 < out["hyp"]["H3"]["граница"],
                      "edge: среднее за порогом, граница — нет (H4 и H3); исход 0")
                check(out["hyp"]["H4"]["опровергнута"] == 0 and out["hyp"]["H3"]["опровергнута"] == 0, "edge: не решено — не опровергнуто")
            if case == "refute":
                check(out["hyp"]["H1"]["опровергнута"] == 1 and out["hyp"]["H3"]["опровергнута"] == 1 and out["hyp"]["H2"]["опровергнута"] == 0,
                      "refute: H1 (верхняя < 0,10) и H3 (нижняя > 0,02) опровергнуты, H2 — нет")
    S = _spec(np.random.default_rng(0))
    with tempfile.TemporaryDirectory() as d:
        _write(d, S); runs = sr.load([d]); runs["cut10"][103]["curve"][-1]["step"] = 290000; v = verdicts(runs)
        check(all(v["hyp"][k]["исход"] is None for k in ("H1", "H1b", "H3")) and v["hyp"]["H2"]["исход"] == 1 and v["уровень установлен"] is None,
              "шаг последней точки 290 000 у одного сида cut10: H1, H1b, H3 — None, уровень None")
        runs = sr.load([d]); runs["solo"][107]["steps"] = 200000; v = verdicts(runs)
        check(v["hyp"]["H4"]["исход"] is None and v["уровень установлен"] == 1, "обучение 200 000 шагов у одного сида solo: H4 — None, уровень не задет")
        runs = sr.load([d]); del runs["shuffle10"][111]; v = verdicts(runs)
        check(v["hyp"]["H3"]["исход"] is None and v["уровень установлен"] is None and v["уровень опровергнут"] is None,
              "пропавший сид shuffle10: H3 — None, уровень и его опровержение — None")
        runs = sr.load([d]); runs["talk10"][100]["tasks"] = list(reversed(runs["talk10"][100]["tasks"])); v = verdicts(runs)
        check(all(v["hyp"][k]["исход"] is None for k in ("H1", "H1b", "H2", "H4")), "разные списки задач у сидов talk10: гипотезы с talk10 — None")
    with tempfile.TemporaryDirectory() as d:
        _write(d, S); runs = sr.load([d])
        for s_ in runs["cut10"]: runs["cut10"][s_]["tasks"] = list(reversed(runs["cut10"][s_]["tasks"]))
        v = verdicts(runs)
        check(all(v["hyp"][k]["исход"] is None for k in ("H1", "H1b", "H3")) and v["hyp"]["H2"]["исход"] == 1, "разные списки задач у ветвей (cut10 целиком): H1, H1b, H3 — None")
    print("social01_test: самопроверка —", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    if "--selftest" in sys.argv: sys.exit(0 if selftest() else 1)
    main(sys.argv[1:])
