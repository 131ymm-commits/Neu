"""Сводка REG32-01 (пилот: сиды 90–99; план — experiments/2026-12-16_REG32-01/README.md). Читает json жизней kid/reg32.py
и пишет таблицу по ветвям и парные разности по сидам. Описательно: пилот ничего не решает, он даёт форму кривых, долю решённых
и разброс для мощности теста.

python3 kid/reg32_read.py <out.json> <папка> [<папка> …] [--mseed N]   — все *.json жизней в папках (рекурсивно по runs/);
    --mseed: зерно мерных наборов, записанное в плане (пилот — 3240, тест — из PREREG); у жизней другое — стоп (р2 № 9 д)
python3 kid/reg32_read.py --selftest

Меры (README §3):
  М1 — решён: точность на длине 7 ≥ 0,9 (мера с двумя горбами: считается доля сидов, а не среднее);
  М2 — среднее по длинам 4–7 (точность − угадывание того же мерного набора);
  М3 — длина 10 (вне обучения): точность − угадывание;
  кривая — точность на длине 7 в последних точках: прирост за последние 25 % шагов (обрыв, если ≥ 0,02);
  проверка вмешательства — точность голов на h_T и пробник h_T (разряды 0–6 a, b mod 7).
Парные разности — только по сидам, которые есть у обеих ветвей; интервал — парный t (kid/tstat.py), 95 % двусторонний.
Таблица исходов (README §5 после р2 № 1, 3, 9) — функция table() этой сводки: вердикты по вопросам, λ и задания теста, строка машин.
Пилот описательный: строка таблицы называет кандидата для теста, а не механизм (ложный уровень серии — README §5)."""
import glob, json, math, os, sys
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
MORE = 3  # README §5 (после Монте-Карло table_null, р2 № 3 г): М1 «помогает» — ≥ 3 сида решил только X и ни одного только Y,
SIGN = .025  # или точный односторонний знаковый критерий по несовпавшим сидам p ≤ 0,025 (8 из 9, 9 из 10); прежнее «на ≥ 3 больше» давало до 0,13 на разность
SPEED_PTS, SPEED_N = 2, 4  # р2 № 3: «ускоряет» — первая точка с длиной 7 ≥ 0,9 раньше на ≥ 2 точки кривой у ≥ 4 сидов, где дошли обе ветви
DRIFT_M1 = 2  # строка 11: машины расходятся — base2 − base или base3 − base по М1 на ≥ 2 сида или интервал М2 не задевает 0
BREAK_N = 3  # «обрыв» ветви — у ≥ 3 сидов длина 7 выросла за последнюю четверть шагов на ≥ 0,02 (still_growing)
OPP = {"reg": "base", "regshuf": "base", "regb": "base", "think": "base2", "thinkpre": "base2", "endmark": "base2",
       "reg1": "base3", "regshuf1": "base3", "regb1": "base3"}  # опора своей машины (README §3)
JOB = {"A": ("base", "reg", "regshuf", "regb"), "B": ("base2", "think", "thinkpre", "endmark"), "C": ("base3", "reg1", "regshuf1", "regb1")}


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


def summary(R, mseed=None):
    steps = sorted({r["steps"] for r in R.values()}); lam = sorted({r["lam"] for r in R.values() if r["lam"]})
    assert len(steps) == 1, f"разное число шагов: {steps}"
    ms = sorted({r.get("mseed", 3240) for r in R.values()}); assert len(ms) == 1, f"разные зёрна мерных наборов: {ms}"  # р1 № 12
    assert mseed is None or ms[0] == mseed, f"зерно мерных наборов жизней {ms[0]}, а в плане {mseed}"  # р2 № 9 д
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
    if set(out["arms"]) == set(ARMS) and all(f"{x}−{y}" in out["pairs"] for x, y in PAIRS): out["table"] = table(out)
    return out


def sign_p(k, n):
    """Точный односторонний знаковый критерий: P(Bin(n, 1/2) ≥ k)."""
    return sum(math.comb(n, i) for i in range(k, n + 1)) / 2 ** n


def m1_helps(n10, n01):
    """М1 «помогает» (README §5): только X решил ≥ MORE сидов, только Y — ни одного; или знаковый p ≤ SIGN по несовпавшим сидам.
    Уровень одной разности при ρ 0 — не выше 0,052 при любой доле решённых (точный перебор, table_null_mc.py); прежнее правило — до 0,132."""
    return (n01 == 0 and n10 >= MORE) or (n10 + n01 > 0 and sign_p(n10, n10 + n01) <= SIGN)


def helps(S, x, y):
    """README §5: X помогает против Y своей машины — М1 по m1_helps или парный 95 % интервал М2 целиком выше 0."""
    p = S["pairs"][f"{x}−{y}"]
    return m1_helps(p["M1_only_first"], p["M1_only_second"]) or p["M2"][1] > 0


def faster(S, x, y):
    """р2 № 3: X ускоряет Y — у ≥ SPEED_N сидов, где обе ветви дошли до 0,9 на кривой, X дошла раньше на ≥ SPEED_PTS точек кривой."""
    ax, ay = S["arms"][x], S["arms"][y]; gap = SPEED_PTS * max(1, S["steps"] // 20); fy = dict(zip(ay["seeds"], ay["first090"]))
    return sum(1 for s, f in zip(ax["seeds"], ax["first090"]) if f is not None and fy.get(s) is not None and f <= fy[s] - gap) >= SPEED_N


def table(S):
    """Таблица исходов пилота (README §5 после р2 № 1, 3, 9) — функция сводки, без суждения задним числом.
    Строка 11 (машины) — всегда отдельно. Строка 1 (база решает) — первой: остальное тогда не смотрится. Иначе — по вопросам:
    головы a (2о, 2, 3, 2н) и голова b (4) по каждой λ, затем выбор λ; шаги и маркер (5, 6, 7, 5н); 8 — сработали обе группы;
    10 — не сработало ничего: обрыв (10о) или плато (10п). Строка 9 снята: её условие — то же «помогает» по М2 (р2 № 3 а).
    «Решает» (М1 ≥ 5 из 10) — только у опоры (строка 1). У добавки само «решает» без перевеса над своей опорой не в счёт: без эффекта
    ветвей при доле решённых 0,3 оно срабатывало часто (table_null_mc_more3.txt)."""
    A = S["arms"]; sol = lambda x: A[x]["solves"]; hp = lambda x, y: helps(S, x, y)
    out = {"rows": [], "lam": [], "jobs": [], "faster": [], "machines": [], "breaks": [x for x in ARMS if A[x]["still_growing"] >= BREAK_N]}
    for b in ("base2", "base3"):
        p = S["pairs"][f"{b}−base"]
        if abs(p["M1_only_first"] - p["M1_only_second"]) >= DRIFT_M1 or p["M2"][1] > 0 or p["M2"][2] < 0: out["machines"].append(b)
    if any(sol(b) for b in ("base", "base2", "base3")):
        out["rows"] = [1]; out["faster"] = [x for x, y in OPP.items() if faster(S, x, y)]
        out["jobs"] = sorted({j for j, arms in JOB.items() for x in out["faster"] if x in arms}); return out
    G = {}
    for lam, (r, sh, b, rb) in ((.3, ("reg", "regshuf", "base", "regb")), (1., ("reg1", "regshuf1", "base3", "regb1"))):
        h, c, k = hp(r, b), hp(r, sh), hp(sh, b); g = []
        if h and c and k: g.append("2о")
        elif h and c: g.append(2)
        elif k: g.append(3)
        elif h: g.append("2н")
        if hp(rb, r): g.append(4)
        G[lam] = g
    fired = [lam for lam in G if G[lam]]
    if len(fired) == 2:  # р2 № 9 а, б: λ — по прямым разностям своей машины; «расходятся» — по интервалам
        pa, pc = S["pairs"]["reg−base"], S["pairs"]["reg1−base3"]; ga, gc = pa["M1_only_first"] - pa["M1_only_second"], pc["M1_only_first"] - pc["M1_only_second"]
        qa, qc = S["pairs"]["reg−regshuf"]["M2"], S["pairs"]["reg1−regshuf1"]["M2"]
        split = (qa[1] > 0 and qc[2] < 0) or (qa[2] < 0 and qc[1] > 0)
        one = .3 if ga > gc else 1. if gc > ga else .3 if pa["M2"][0] > pc["M2"][0] else 1. if pc["M2"][0] > pa["M2"][0] else None
        fired = [.3, 1.] if split or one is None else [one]
    out["lam"] = fired
    for lam in fired: out["rows"] += [(x, lam) for x in G[lam]]
    out["jobs"] = [{.3: "A", 1.: "C"}[lam] for lam in fired]
    th, tp, te = hp("think", "base2"), hp("think", "thinkpre"), hp("think", "endmark")
    gb = ([5] if th and tp and te else []) + ([6] if hp("endmark", "base2") else []) + ([7] if hp("thinkpre", "base2") else [])
    if th and not gb: gb = ["5н"]
    out["rows"] += gb
    if gb: out["jobs"].append("B")
    if fired and gb: out["rows"].append(8)
    if not out["rows"]: out["rows"] = ["10о" if out["breaks"] else "10п"]; out["jobs"] = sorted({j for j, arms in JOB.items() for x in out["breaks"] if x in arms})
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
    if "table" in S:
        t = S["table"]
        L.append(f"таблица исходов (README §5): строки {t['rows']}; λ теста {t['lam']}; задания теста {t['jobs']}; ускоряют свою опору {t['faster']}; "
                 f"обрыв (≥ {BREAK_N} сидов растут в конце) {t['breaks']}; машины расходятся (строка 11): {t['machines'] or 'нет'}")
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
    # р2 № 1, 3, 9: таблица исходов — функция сводки. Сводка S строится вручную (мимо summary); литералы — README §5
    def mkS(sol=(), pairs=None, f090=None, grow=None):
        arms = {a_: {"solves": a_ in sol, "seeds": list(range(90, 100)), "first090": (f090 or {}).get(a_, [None] * 10), "still_growing": (grow or {}).get(a_, 0)} for a_ in ARMS}
        pr = {f"{x}−{y}": {"M1_only_first": 0, "M1_only_second": 0, "M2": [0., -.1, .1]} for x, y in PAIRS}
        for k, v in (pairs or {}).items(): pr[k] = dict(pr[k], **v)
        return {"steps": 1000000, "arms": arms, "pairs": pr}
    up, dn = {"M2": [.05, .01, .09]}, {"M2": [-.05, -.09, -.01]}; tb = lambda **k: table(mkS(**k))
    hb = [helps(mkS(pairs={"reg−base": v}), "reg", "base") for v in ({"M1_only_first": 3}, {"M1_only_first": 2}, {"M1_only_first": 4, "M1_only_second": 2},
                                                                    {"M2": [.05, 0., .1]}, {"M2": [.05, .0001, .1]})]
    ok.append(("«помогает»: только X решил 3, только Y 0 — да; 2 — нет; 4 против 2 — нет; нижняя граница М2 ровно 0 — нет, 0,0001 — да", hb == [True, False, False, False, True]))
    hs = [m1_helps(a_, b_) for a_, b_ in ((4, 1), (6, 1), (7, 1), (8, 1), (8, 2), (9, 1), (6, 0), (10, 0), (0, 0), (0, 3))]
    ok.append(("М1 «помогает»: 4:1, 6:1, 7:1 (p 0,035), 8:2 (p 0,055) — нет; 8:1 (p 0,0195), 9:1, 6:0, 10:0 — да; 0:0 и 0:3 — нет; знаковый p 3:0 — 0,125, 8:1 — 10/512",
               hs == [False, False, False, True, False, True, True, True, False, False] and sign_p(3, 3) == .125 and sign_p(8, 9) == 10 / 512 and sign_p(0, 4) == 1.))
    f4 = {"reg": [100000] * 4 + [None] * 6, "base": [200000] * 4 + [None] * 6}
    fb = [faster(mkS(f090=f4), "reg", "base"), faster(mkS(f090={"reg": [100000] * 3 + [None] * 7, "base": [200000] * 10}), "reg", "base"),
          faster(mkS(f090={"reg": [100000] * 4 + [None] * 6, "base": [150000] * 10}), "reg", "base"), faster(mkS(f090={"reg": [100000] * 10, "base": [None] * 10}), "reg", "base")]
    ok.append(("«ускоряет»: на 2 точки кривой (100 000 шагов) у 4 сидов — да; у 3 — нет; на 1 точку — нет; опора не дошла — не в счёт", fb == [True, False, False, False]))
    t1 = tb(sol={"base2"}, f090=f4); t1b = tb(sol={"base3", "reg"}, pairs={"reg−regshuf": up})
    ok.append(("строка 1: база (любая из трёх) решает — только строка 1; задания — по ускоряющим добавкам", t1["rows"] == [1] and t1["faster"] == ["reg"] and t1["jobs"] == ["A"]
               and t1b["rows"] == [1] and t1b["faster"] == [] and t1b["jobs"] == []))
    six = {"M1_only_first": 6}
    rw = [tb(pairs={"reg−base": six, "reg−regshuf": up})["rows"], tb(pairs={"reg−base": six, "reg−regshuf": up, "regshuf−base": up})["rows"], tb(pairs={"regshuf−base": up})["rows"],
          tb(pairs={"reg−base": six, "regshuf−base": six})["rows"], tb(pairs={"reg−base": up})["rows"], tb(pairs={"regb−reg": up})["rows"], tb(pairs={"regb−reg": six})["rows"],
          tb(pairs={"reg−base": six, "regb−base": six})["rows"], tb(pairs={"reg−regshuf": up})["rows"],
          tb(sol={"reg", "regshuf", "regb"}, pairs={"reg−base": {"M1_only_first": 1}, "regshuf−base": {"M1_only_first": 2}})["rows"]]
    ok.append(("головы: содержание (2), оба (2о), счётчик (3; и когда обе ветви решают против base, а друг друга — нет), не различено (2н), голова b (4; по М1 и М2), "
               "regb и reg обе против base без regb − reg — 2н; reg − regshuf без помощи против base — ничего; «решает» без перевеса над base — не в счёт",
               rw == [[(2, .3)], [("2о", .3)], [(3, .3)], [(3, .3)], [("2н", .3)], [(4, .3)], [(4, .3)], [("2н", .3)], ["10п"], ["10п"]]))
    la = [tb(pairs={"reg−base": {"M1_only_first": 3}, "reg1−base3": {"M1_only_first": 4}}), tb(pairs={"reg−base": {"M2": [.05, .01, .09]}, "reg1−base3": {"M2": [.03, .01, .05]}}),
          tb(pairs={"reg−base": up, "reg1−base3": up}), tb(pairs={"reg−base": {"M1_only_first": 3}, "reg1−base3": {"M1_only_first": 4}, "reg−regshuf": up, "reg1−regshuf1": dn}),
          tb(pairs={"reg1−base3": up})]
    ok.append(("λ теста: по М1 своей машины (3 против 4 — λ 1), затем по М2 (0,05 против 0,03 — λ 0,3), ничья — оба; reg − regshuf и reg1 − regshuf1 расходятся по интервалам — оба; одна λ — она",
               [x["lam"] for x in la] == [[1.], [.3], [.3, 1.], [.3, 1.], [1.]] and la[0]["rows"] == [("2н", 1.)] and la[0]["jobs"] == ["C"] and la[2]["jobs"] == ["A", "C"]
               and la[3]["rows"] == [(2, .3), ("2н", 1.)]))
    bw = [tb(pairs={"think−base2": up, "think−thinkpre": up, "think−endmark": up})["rows"], tb(pairs={"endmark−base2": up})["rows"], tb(pairs={"thinkpre−base2": {"M1_only_first": 5}})["rows"],
          tb(pairs={"think−base2": up})["rows"], tb(pairs={"think−base2": up, "think−thinkpre": up})["rows"], tb(pairs={"think−base2": up, "endmark−base2": up})["rows"],
          tb(pairs={"think−thinkpre": up, "think−endmark": up})["rows"], tb(sol={"think", "thinkpre", "endmark"}, pairs={"think−base2": {"M1_only_first": 2}})["rows"]]
    ok.append(("шаг и маркер: ступень сверх флага и смещений (5), флаг (6), начальное состояние из смещений (7; М1 5:0), think без различения (5н); think − контроли без помощи против base2 — ничего; "
               "«решает» без перевеса над base2 — не в счёт", bw == [[5], [6], [7], ["5н"], ["5н"], [6], ["10п"], ["10п"]]))
    # мои мутанты правок р2 (run_mut_r2fix.py: Q13, Q37, Q39 жили): «решает» у regb без перевеса над reg, задание B без голов, печать таблицы
    q13 = [tb(sol={"regb"}, pairs={"regb−reg": {"M1_only_first": 1}, "regb−base": {"M1_only_first": 1}})["rows"], tb(sol={"regb1"}, pairs={"regb1−reg1": {"M1_only_first": 1}})["rows"]]
    ok.append(("строка 4: regb (regb1) решает 5, reg — 4 на тех же сидах (перевес 1:0) — не в счёт", q13 == [["10п"], ["10п"]]))
    ok.append(("задание B — и без голов: флаг конца (6) — [B], think без различения (5н) — [B]", tb(pairs={"endmark−base2": up})["jobs"] == ["B"] and tb(pairs={"think−base2": up})["jobs"] == ["B"]))
    t8 = tb(pairs={"reg−base": six, "reg−regshuf": up, "think−base2": up})
    ok.append(("строка 8: головы и шаг вместе — обе группы, задания A и B", t8["rows"] == [(2, .3), "5н", 8] and t8["jobs"] == ["A", "B"]))
    t10 = [tb(), tb(grow={"reg": 3}), tb(grow={"reg": 2}), tb(grow={"think": 3, "regb1": 4})]
    ok.append(("строка 10: ничего не сработало — плато (10п) или обрыв (10о: у ветви ≥ 3 сидов растут в конце), задания — с ветвями обрыва",
               [x["rows"] for x in t10] == [["10п"], ["10о"], ["10п"], ["10о"]] and t10[1]["breaks"] == ["reg"] and t10[1]["jobs"] == ["A"] and t10[3]["jobs"] == ["B", "C"] and t10[0]["jobs"] == []))
    mc = [tb(pairs={"base2−base": {"M1_only_first": 2}})["machines"], tb(pairs={"base2−base": {"M1_only_first": 1}})["machines"], tb(pairs={"base3−base": dn})["machines"],
          tb(pairs={"base3−base": {"M2": [0., -.01, .01]}})["machines"], tb(sol={"base"}, pairs={"base2−base": {"M1_only_second": 3}})["machines"]]
    ok.append(("строка 11 — отдельно и всегда: base2 − base по М1 на 2 — да, на 1 — нет; base3 − base, интервал М2 ниже 0 — да, задевает 0 — нет; и при строке 1",
               mc == [["base2"], [], ["base3"], [], ["base2"]]))
    try: summary(R, 3250); m_bad = False
    except AssertionError: m_bad = True
    ok.append(("печать сводки несёт строку таблицы: номера строк, λ и задания теста", f"таблица исходов (README §5): строки {SC['table']['rows']}; λ теста {SC['table']['lam']}; задания теста {SC['table']['jobs']}" in show(SC)))
    ok.append(("зерно в плане (--mseed) другое, чем у жизней — стоп; то же — сводка (р2 № 9 д); таблица — только при всех 12 ветвях",
               m_bad and summary(R, 3240)["mseed"] == 3240 and "table" not in S and "table" in SC))
    import subprocess, tempfile  # командная строка: --mseed доходит до сводки
    td = tempfile.mkdtemp(); [json.dump(v, open(os.path.join(td, f"{k[0]}_s{k[1]}.json"), "w")) for k, v in RC.items()]
    cl = [subprocess.run([sys.executable, os.path.abspath(__file__), os.path.join(td, "o.json"), td, "--mseed", m], capture_output=True, text=True, timeout=60).returncode for m in ("3250", "3240")]
    oj = json.load(open(os.path.join(td, "o.json"))) if os.path.exists(os.path.join(td, "o.json")) else {}
    ok.append(("командная строка: --mseed 3250 при жизнях 3240 — отказ, --mseed 3240 — сводка с таблицей", cl[0] != 0 and cl[1] == 0 and oj.get("mseed") == 3240 and "table" in oj))
    for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
    print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); return all(v for _, v in ok)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    a = sys.argv[2:]; ms = None
    if "--mseed" in a: i = a.index("--mseed"); ms = int(a[i + 1]); a = a[:i] + a[i + 2:]
    S = summary(load(a), ms); json.dump(S, open(sys.argv[1], "w"), ensure_ascii=False, indent=1); print(show(S))
