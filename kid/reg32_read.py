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

ARMS = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1")
# пары одной машины: задание A — base, reg, regshuf, regb; B — base2, think, thinkpre, endmark; C — base3, reg1, regshuf1, regb1 (λ = 1, р1 № 5).
# base2 − base и base3 − base — повтор base между машинами
PAIRS = (("reg", "base"), ("reg", "regshuf"), ("regb", "reg"), ("regb", "base"), ("regshuf", "base"),
         ("think", "base2"), ("think", "thinkpre"), ("thinkpre", "base2"), ("base2", "base"),
         ("endmark", "base2"), ("think", "endmark"),
         ("reg1", "base3"), ("reg1", "regshuf1"), ("regb1", "reg1"), ("regb1", "base3"), ("regshuf1", "base3"), ("base3", "base"))
SOLVES = 5  # README §5 (р1 № 4): ветвь «решает», если М1 ≥ 5 из 10 сидов
SOLVED = .9
TAIL = .25  # доля последних шагов для проверки плато
GROW = .02
EPS = 1e-9  # REG32-01 р1 № 10: рост — доли k/1000; разность ровно 0,02 во float бывает 0,019999999999999997 (278 из 981 пар)


def m2(r): return float(np.mean([r["final"][f"acc{L}"] - r["guess"][f"guess{L}"] for L in (4, 5, 6, 7)]))
def m3(r): return r["final"]["acc10"] - r["guess"]["guess10"]
def first090(r):
    """Мера скорости (р1 № 4): первая точка кривой, где длина 7 ≥ 0,9; None — не дошла."""
    return next((x["step"] for x in r["curve"] if x["acc7"] >= SOLVED - EPS), None)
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
    ms = sorted({r.get("mseed", 3240) for r in R.values()}); assert len(ms) == 1, f"разные зёрна мерных наборов: {ms}"  # р1 № 12
    out = {"steps": steps[0], "lam": lam, "mseed": ms[0], "arms": {}, "pairs": {}}
    for a in ARMS:
        rs = [R[k] for k in sorted(R) if k[0] == a]
        if not rs: continue
        out["arms"][a] = {
            "seeds": [r["seed"] for r in rs], "n": len(rs),
            "M1_solved": int(sum(solved(r) for r in rs)), "M1_share": round(sum(solved(r) for r in rs) / len(rs), 4),
            "solves": int(sum(solved(r) for r in rs)) >= SOLVES, "first090": [first090(r) for r in rs],
            "acc7": [round(r["final"]["acc7"], 4) for r in rs], "guess7": round(rs[0]["guess"]["guess7"], 4),
            "M2_mean": round(float(np.mean([m2(r) for r in rs])), 4), "M2_sd": round(float(np.std([m2(r) for r in rs], ddof=1)), 4) if len(rs) > 1 else None,
            "M3_mean": round(float(np.mean([m3(r) for r in rs])), 4),
            "tail_growth7": [round(tail_growth(r), 4) for r in rs], "still_growing": int(sum(tail_growth(r) >= GROW - EPS for r in rs)),
            "probe_mean": {k: round(float(np.mean([r["probe"][k]["acc"] for r in rs])), 4) for k in [f"a{j}" for j in range(7)] + ["bmod7"]},
            **({"heads_mean": {k: round(float(np.mean([r["heads"][k] for r in rs])), 4) for k in rs[0]["heads"]}} if "heads" in rs[0] else {}),
            **({"probe_prev_mean": {k: round(float(np.mean([r["probe_prev"][k]["acc"] for r in rs])), 4) for k in rs[0]["probe_prev"]}} if all("probe_prev" in r for r in rs) else {}),
            **({"self_mean": {L: round(float(np.mean([r["self"][f"self{L}"] for r in rs])), 4) for L in (4, 7, 10)}} if all("self" in r for r in rs) else {}),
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
    L = [f"REG32-01, сводка: {S['steps']} шагов, λ голов {S['lam']}, зерно мерных наборов {S.get('mseed')}"]
    for a, v in S["arms"].items():
        L.append(f"{a}: n {v['n']}, решено (длина 7 ≥ {SOLVED}) {v['M1_solved']} из {v['n']}; М2 {v['M2_mean']} (ст. откл. {v['M2_sd']}); М3 {v['M3_mean']}; "
                 f"растут в конце {v['still_growing']}; длина 7: {v['acc7']} (угадывание {v['guess7']}); решает (≥ {SOLVES}): {'да' if v['solves'] else 'нет'}; "
                 f"первый шаг с длиной 7 ≥ {SOLVED}: {v['first090']}")
        L.append(f"   пробник h_T: " + " ".join(f"{k} {x}" for k, x in v["probe_mean"].items()) + ("; головы: " + " ".join(f"{k} {x}" for k, x in v["heads_mean"].items()) if "heads_mean" in v else ""))
        if "probe_prev_mean" in v: L.append(f"   пробник h_T−1 (a_k; b — (b // 10) mod 7): " + " ".join(f"{k} {x}" for k, x in v["probe_prev_mean"].items()))
        if "self_mean" in v: L.append(f"   самообман со знаком (уверенность − точность), длины 4, 7, 10: " + " ".join(f"{x}" for x in v["self_mean"].values()))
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
    ok.append(("«решает» — М1 ≥ 5 из 10 (reg 6 — да, base 0 — нет); скорость — первая точка кривой с длиной 7 ≥ 0,9", S["arms"]["reg"]["solves"] and not S["arms"]["base"]["solves"]
               and first090(r) is None and first090(fake("base", 2, .95)) == 50 and first090(fake("base", 3, .5, base_curve=[{"step": s, "acc5": .5, "acc7": (.9 if s >= 300 else .89), "acc10": .3} for s in range(50, 1001, 50)])) == 300))
    R5 = dict(R); R5[("reg", 93)] = dict(R[("reg", 93)], mseed=3250)
    try: summary(R5); ok.append(("разные зёрна мерных наборов останавливают сводку", False))
    except AssertionError: ok.append(("разные зёрна мерных наборов останавливают сводку", True))
    RC = dict(RT)
    for s in range(90, 100):  # задания C (λ = 1) и endmark в B
        RC[("base3", s)] = fake("base3", s, .3); RC[("reg1", s)] = fake("reg1", s, .95 if s < 93 else .5); RC[("regshuf1", s)] = fake("regshuf1", s, .3)
        RC[("regb1", s)] = fake("regb1", s, .3); RC[("endmark", s)] = fake("endmark", s, .3 if s < 99 else .95)
    SC = summary(RC)
    ok.append(("пары заданий C и endmark: reg1 − base3 (только reg1 3), endmark − base2, think − endmark (только think 8, только endmark 1); base3 − base", SC["pairs"]["reg1−base3"]["M1_only_first"] == 3
               and {"reg1−regshuf1", "regb1−reg1", "regb1−base3", "regshuf1−base3", "base3−base", "endmark−base2", "think−endmark"} <= set(SC["pairs"])
               and SC["pairs"]["think−endmark"]["M1_only_first"] == 8 and SC["pairs"]["think−endmark"]["M1_only_second"] == 1))
    # мои мутанты правок р1 (run_mut_r1fix.py: R01, R02, R09–R11, R14 жили): граница «решает», все 12 ветвей, пробник h_T−1 и самообман в сводке
    ok.append(("все 12 ветвей в сводке (литералы README §3), endmark решил 1", set(SC["arms"]) == {"base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark",
               "base3", "reg1", "regshuf1", "regb1"} and SC["arms"]["endmark"]["M1_solved"] == 1))
    RB = dict(RC)
    for s in range(90, 100):  # ровно 5 решённых — «решает», 4 — нет (литерал README §5: М1 ≥ 5 из 10)
        RB[("reg1", s)] = fake("reg1", s, .95 if s < 95 else .5); RB[("regshuf1", s)] = fake("regshuf1", s, .95 if s < 94 else .5)
    SB = summary(RB)
    ok.append(("граница «решает»: 5 из 10 — да, 4 из 10 — нет", SB["arms"]["reg1"]["M1_solved"] == 5 and SB["arms"]["reg1"]["solves"] is True
               and SB["arms"]["regshuf1"]["M1_solved"] == 4 and SB["arms"]["regshuf1"]["solves"] is False))
    RP = dict(RC)
    for s in range(90, 100):  # новые поля жизни: пробник h_T−1, уверенность и самообман — числа, отличные от пробника h_T и друг от друга
        for a_ in ("base3", "reg1", "endmark"):
            r_ = dict(RC[(a_, s)]); r_["probe_prev"] = {**{f"a{k}": {"acc": .6 + .01 * k + .001 * (s - 90), "major": .1} for k in range(7)}, "bmod7": {"acc": .2 + .002 * (s - 90), "major": .15}}
            r_["conf"] = {f"conf{L}": .5 + .01 * L for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)}; r_["self"] = {f"self{L}": .001 * L + .0002 * (s - 90) for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)}
            RP[(a_, s)] = r_
    SP = summary(RP); e_ = SP["arms"]["endmark"]
    ok.append(("сводка: пробник h_T−1 — среднее probe_prev (a3 0,6345; b 0,209), самообман — среднее self на длинах 4, 7, 10 (0,0049; 0,0079; 0,0109); у ветвей без полей — нет",
               abs(e_["probe_prev_mean"]["a3"] - .6345) < 1e-9 and abs(e_["probe_prev_mean"]["bmod7"] - .209) < 1e-9 and e_["probe_mean"]["a3"] == .5
               and list(e_["self_mean"]) == [4, 7, 10] and all(abs(e_["self_mean"][L] - v) < 1e-9 for L, v in ((4, .0049), (7, .0079), (10, .0109)))
               and "probe_prev_mean" not in SP["arms"]["think"] and "self_mean" not in SP["arms"]["think"]))
    R4 = dict(R); R4[("base", 90)] = dict(R[("base", 90)], steps=500)
    try: summary(R4); ok.append(("разное число шагов останавливает сводку", False))
    except AssertionError: ok.append(("разное число шагов останавливает сводку", True))
    for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
    print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); return all(v for _, v in ok)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    S = summary(load(sys.argv[2:])); json.dump(S, open(sys.argv[1], "w"), ensure_ascii=False, indent=1); print(show(S))
