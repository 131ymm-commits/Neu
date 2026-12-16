"""Сводка REG32-01 (пилот: сиды 90–99; план — experiments/2026-12-16_REG32-01/README.md). Читает json жизней kid/reg32.py
и пишет таблицу по ветвям и парные разности по сидам. Описательно: пилот ничего не решает, он даёт форму кривых, долю решённых
и разброс для мощности теста.

python3 kid/reg32_read.py <out.json> <папка> [<папка> …]   — все *.json жизней в папках (рекурсивно по runs/)
python3 kid/reg32_read.py --selftest

Меры (README §3):
  М1 — решён: точность на длине 7 ≥ 0,9 (мера с двумя горбами: считается доля сидов, а не среднее);
  М2 — среднее по длинам 4–7 (точность − угадывание того же мерного набора);
  М3 — длина 10 (вне обучения): точность − угадывание;
  кривая — точность на длине 7 в последних точках: прирост за последние 25 % шагов (обрыв, если ≥ 0,02);
  проверка вмешательства — точность голов на h_T и пробник h_T (разряды 0–6 a, b mod 7).
Парные разности — только по сидам, которые есть у обеих ветвей; интервал — парный t (kid/tstat.py), 95 % двусторонний."""
import glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t

ARMS = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre")
# пары одной машины: задание A — base, reg, regshuf, regb; задание B — base2, think, thinkpre. base2 − base — повтор base между машинами
PAIRS = (("reg", "base"), ("reg", "regshuf"), ("regb", "reg"), ("regb", "base"), ("regshuf", "base"),
         ("think", "base2"), ("think", "thinkpre"), ("thinkpre", "base2"), ("base2", "base"))
SOLVED = .9
TAIL = .25  # доля последних шагов для проверки плато
GROW = .02


def m2(r): return float(np.mean([r["final"][f"acc{L}"] - r["guess"][f"guess{L}"] for L in (4, 5, 6, 7)]))
def m3(r): return r["final"]["acc10"] - r["guess"]["guess10"]
def solved(r): return r["final"]["acc7"] >= SOLVED


def tail_growth(r):
    """Прирост точности на длине 7 за последние TAIL шагов: последняя точка кривой минус точка на (1 − TAIL)·steps (ближайшая не позже)."""
    c = r["curve"]; s0 = (1 - TAIL) * r["steps"]; ref = [x for x in c if x["step"] <= s0]
    return c[-1]["acc7"] - (ref[-1]["acc7"] if ref else c[0]["acc7"])


def load(dirs):
    R = {}
    for d in dirs:
        for f in sorted(glob.glob(os.path.join(d, "**", "*.json"), recursive=True)):
            x = json.load(open(f))
            if not (isinstance(x, dict) and x.get("arm") in ARMS and "final" in x): continue
            k = (x["arm"], x["seed"]); assert k not in R, f"повтор жизни {k}: {f}"
            R[k] = x
    return R


def summary(R):
    steps = sorted({r["steps"] for r in R.values()}); lam = sorted({r["lam"] for r in R.values() if r["lam"]})
    assert len(steps) == 1, f"разное число шагов: {steps}"
    out = {"steps": steps[0], "lam": lam, "arms": {}, "pairs": {}}
    for a in ARMS:
        rs = [R[k] for k in sorted(R) if k[0] == a]
        if not rs: continue
        out["arms"][a] = {
            "seeds": [r["seed"] for r in rs], "n": len(rs),
            "M1_solved": int(sum(solved(r) for r in rs)), "M1_share": round(sum(solved(r) for r in rs) / len(rs), 4),
            "acc7": [round(r["final"]["acc7"], 4) for r in rs], "guess7": round(rs[0]["guess"]["guess7"], 4),
            "M2_mean": round(float(np.mean([m2(r) for r in rs])), 4), "M2_sd": round(float(np.std([m2(r) for r in rs], ddof=1)), 4) if len(rs) > 1 else None,
            "M3_mean": round(float(np.mean([m3(r) for r in rs])), 4),
            "tail_growth7": [round(tail_growth(r), 4) for r in rs], "still_growing": int(sum(tail_growth(r) >= GROW for r in rs)),
            "probe_mean": {k: round(float(np.mean([r["probe"][k]["acc"] for r in rs])), 4) for k in [f"a{j}" for j in range(7)] + ["bmod7"]},
            **({"heads_mean": {k: round(float(np.mean([r["heads"][k] for r in rs])), 4) for k in rs[0]["heads"]}} if "heads" in rs[0] else {}),
            "seconds_max": max(r["seconds"] for r in rs)}
    for x, y in PAIRS:
        common = sorted({s for (a, s) in R if a == x} & {s for (a, s) in R if a == y})
        if len(common) < 2: continue
        bx = [R[(x, s)] for s in common]; by = [R[(y, s)] for s in common]
        # парный план: у ветвей одного сида одни числа обучения и одни общие веса до обучения (хеши из kid/reg32.py run)
        assert all(a_["data_hash"] == b_["data_hash"] and a_["init_hash"] == b_["init_hash"] for a_, b_ in zip(bx, by)), f"нарушен парный план {x}−{y}"
        out["pairs"][f"{x}−{y}"] = {"seeds": common,
            "M2": paired_t([m2(a_) - m2(b_) for a_, b_ in zip(bx, by)]), "M3": paired_t([m3(a_) - m3(b_) for a_, b_ in zip(bx, by)]),
            "M1_only_first": int(sum(solved(a_) and not solved(b_) for a_, b_ in zip(bx, by))),
            "M1_only_second": int(sum(solved(b_) and not solved(a_) for a_, b_ in zip(bx, by))),
            "same_final": int(sum(a_["final"] == b_["final"] for a_, b_ in zip(bx, by)))}  # сидов с бит в бит теми же ответами (для base2 − base: повтор между машинами)
    return out


def show(S):
    L = [f"REG32-01, сводка: {S['steps']} шагов, λ голов {S['lam']}"]
    for a, v in S["arms"].items():
        L.append(f"{a}: n {v['n']}, решено (длина 7 ≥ {SOLVED}) {v['M1_solved']} из {v['n']}; М2 {v['M2_mean']} (ст. откл. {v['M2_sd']}); М3 {v['M3_mean']}; "
                 f"растут в конце {v['still_growing']}; длина 7: {v['acc7']} (угадывание {v['guess7']})")
        L.append(f"   пробник h_T: " + " ".join(f"{k} {x}" for k, x in v["probe_mean"].items()) + ("; головы: " + " ".join(f"{k} {x}" for k, x in v["heads_mean"].items()) if "heads_mean" in v else ""))
    for p, v in S["pairs"].items():
        L.append(f"{p}: М2 {v['M2']}, М3 {v['M3']}; решил только первый {v['M1_only_first']}, только второй {v['M1_only_second']}; бит в бит {v['same_final']} (сиды {v['seeds'][0]}–{v['seeds'][-1]})")
    return "\n".join(L)


def selftest():
    ok = []; rng = np.random.default_rng(0)
    def fake(arm, seed, acc7, base_curve=None, heads=False, steps=1000):
        g = {f"guess{L}": .1 for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)}; f = {f"acc{L}": .5 for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)}; f["acc7"] = acc7; f["acc10"] = acc7 - .1
        c = base_curve or [{"step": s, "acc5": .5, "acc7": acc7, "acc10": .3} for s in range(50, steps + 1, 50)]
        r = {"arm": arm, "seed": seed, "steps": steps, "lam": .3 if arm in ("reg", "regshuf", "regb") else 0., "final": f, "guess": g, "curve": c,
             "probe": {**{f"a{k}": {"acc": .5, "major": .1} for k in range(7)}, "bmod7": {"acc": .15, "major": .15}},
             "data_hash": seed * 7, "init_hash": seed * 3., "seconds": 10.}
        if arm in ("reg", "regshuf", "regb"): r["heads"] = {f"a{k}": .9 for k in range(7)}
        return r
    R = {}
    for s in range(90, 100):
        R[("base", s)] = fake("base", s, .3 + .01 * (s - 90)); R[("reg", s)] = fake("reg", s, .95 if s < 96 else .5)
        R[("regshuf", s)] = fake("regshuf", s, .3); R[("regb", s)] = fake("regb", s, .92 if s < 99 else .9)  # сид 99: ровно на пороге
    S = summary(R)
    ok.append(("М1: решённые считаются по порогу 0,9 на длине 7", S["arms"]["reg"]["M1_solved"] == 6 and S["arms"]["regb"]["M1_solved"] == 10 and S["arms"]["base"]["M1_solved"] == 0))
    # М2 у base сида 90: длины 4–6 — 0,5 − 0,1, длина 7 — 0,3 − 0,1 → (0,4·3 + 0,2) / 4 = 0,35
    ok.append(("М2 = среднее по длинам 4–7 (точность − угадывание)", abs(m2(R[("base", 90)]) - .35) < 1e-12))
    d = [m2(R[("reg", s)]) - m2(R[("base", s)]) for s in range(90, 100)]
    ok.append(("парная разность reg − base = парный t по сидам", S["pairs"]["reg−base"]["M2"] == paired_t(d)))
    ok.append(("М1 парно: решил только reg — 6, только base — 0", S["pairs"]["reg−base"]["M1_only_first"] == 6 and S["pairs"]["reg−base"]["M1_only_second"] == 0))
    ok.append(("М1 парно, когда решают обе: regb − reg — только regb 4 (сиды 96–99), только reg 0", S["pairs"]["regb−reg"]["M1_only_first"] == 4 and S["pairs"]["regb−reg"]["M1_only_second"] == 0))
    cg = [{"step": s, "acc5": .5, "acc7": .2 + .5 * s / 1000, "acc10": .3} for s in range(50, 1001, 50)]
    r = fake("base", 1, .7, base_curve=cg)
    ok.append(("плато: прирост за последние 25 % шагов (0,7 − 0,575)", abs(tail_growth(r) - (.7 - (.2 + .5 * .75))) < 1e-12))
    R2 = dict(R); R2[("reg", 95)] = dict(R[("reg", 95)], data_hash=1)
    try: summary(R2); ok.append(("нарушение парного плана останавливает сводку", False))
    except AssertionError: ok.append(("нарушение парного плана останавливает сводку", True))
    R3 = {k: v for k, v in R.items() if not (k[0] == "regshuf" and k[1] > 94)}
    S3 = summary(R3); ok.append(("пары — только по общим сидам", S3["pairs"]["reg−regshuf"]["seeds"] == [90, 91, 92, 93, 94]))
    RT = dict(R)
    for s in range(90, 100):  # задание B: base2 = base у сидов 90–94 (та же машина), у 95–99 — другие ответы; think решает у 90–97, thinkpre — нет
        RT[("base2", s)] = fake("base2", s, .3 + .01 * (s - 90) if s < 95 else .31 + .01 * (s - 90)); RT[("think", s)] = fake("think", s, .95 if s < 98 else .4)
        RT[("thinkpre", s)] = fake("thinkpre", s, .3)
    for s in (95, 96):  # длина 7 та же, что у base, а длина 5 другая: «бит в бит» — по всем длинам, не только по 7
        b2 = fake("base2", s, .3 + .01 * (s - 90)); b2["final"]["acc5"] = .51; RT[("base2", s)] = b2
    ST = summary(RT)
    ok.append(("ветви шагов: think решил 8, thinkpre 0; think − base2: только think 8, только base2 0", ST["arms"]["think"]["M1_solved"] == 8 and ST["arms"]["thinkpre"]["M1_solved"] == 0
               and ST["pairs"]["think−base2"]["M1_only_first"] == 8 and ST["pairs"]["think−base2"]["M1_only_second"] == 0 and "heads_mean" not in ST["arms"]["think"]))
    ok.append(("повтор base между машинами: base2 − base — бит в бит 5 сидов из 10 (у 95, 96 та же длина 7, другая 5), у прочих пар — 0", ST["pairs"]["base2−base"]["same_final"] == 5
               and ST["pairs"]["think−thinkpre"]["same_final"] == 0 and ST["pairs"]["think−thinkpre"]["M2"] == paired_t([m2(RT[("think", s)]) - m2(RT[("thinkpre", s)]) for s in range(90, 100)])))
    ok.append(("λ голов — только у ветвей с головами: [0,3]", ST["lam"] == [.3]))
    R4 = dict(R); R4[("base", 90)] = dict(R[("base", 90)], steps=500)
    try: summary(R4); ok.append(("разное число шагов останавливает сводку", False))
    except AssertionError: ok.append(("разное число шагов останавливает сводку", True))
    for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
    print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); return all(v for _, v in ok)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    S = summary(load(sys.argv[2:])); json.dump(S, open(sys.argv[1], "w"), ensure_ascii=False, indent=1); print(show(S))
