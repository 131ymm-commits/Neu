"""REG32-01 р3, проверяющий: патч к проверкам kid/reg32_read.py — то, чего не видят --selftest, kid/test_reg32_read_r1.py,
kid/test_reg32_boundary_r1.py и kid/test_reg32_read_r2.py после правок р2 (таблица исходов — функция сводки).
python3 test_reg32_read_r3.py [<корень с kid/>]     (≈ 1 с)
Ожидания — литералы README (§3: задания и ветви, «сравнение — только с ветвью своей машины»; §5: слова таблицы, порядок, строки 1, 5, 5н,
11, выбор λ), а не константы кода. Таблица строится и по ручной сводке (мимо summary), и через summary() по поддельным жизням.
Убивает мои живые мутанты р3: R14–R18 (опоры и задания), R40 («ускоряет» — раньше или позже), R42 (строка 11 без «М2 выше 0»),
R45 и R87 (строка 1 от base и от base3), R58 (расхождение интервалов в обратную сторону), R61 (М1 выбора λ без вычета второго),
R68 (строка 5 без think − thinkpre), R84–R86 (печать строки таблицы).
Копия автора (16.12.2026, после вердиктов р3): правки только в mkS и проверках 1, 2, 6б, 7 — строка 1 теперь описательная, по пулу трёх опор
(≥ 15 из 30), и добавки не закрывает (р3 № 1); каждая правка помечена «копия автора». Прочее — как в reviewer/rounds/2026-12-16_REG32-01_3.
Р4 проверяющего: проверки 8–11 — мои живые мутанты правок ea093902 U36, U21, U47, U96; 12–14 — второй заход против патча (V10, V13, V15)
(reviewer/rounds/2026-12-16_REG32-01_4).
Копия автора (16.12.2026, после вердиктов р4): патч р4 проверяющего (reviewer/rounds/2026-12-16_REG32-01_4/patch/) внесён без изменений."""
import os, sys
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32_read as RD
ok = []
def chk(name, cond): ok.append((name, bool(cond)))

# README §3: задания и ветви; опора добавки — база её задания (сравнения «только внутри задания одной машины»)
JOBS = {"A": ("base", "reg", "regshuf", "regb"), "B": ("base2", "think", "thinkpre", "endmark"), "C": ("base3", "reg1", "regshuf1", "regb1")}
ALL = [a for v in JOBS.values() for a in v]
ADD = {a: (j, v[0]) for j, v in JOBS.items() for a in v[1:]}  # добавка → (задание, опора)
PAIRS = [("reg", "base"), ("reg", "regshuf"), ("regb", "reg"), ("regb", "base"), ("regshuf", "base"), ("think", "base2"), ("think", "thinkpre"),
         ("thinkpre", "base2"), ("endmark", "base2"), ("think", "endmark"), ("reg1", "base3"), ("reg1", "regshuf1"), ("regb1", "reg1"),
         ("regb1", "base3"), ("regshuf1", "base3"), ("base2", "base"), ("base3", "base")]  # README §3: A, B, C и между машинами
ZERO = [0., -.1, .1]; UP = [.05, .01, .09]; DN = [-.05, -.09, -.01]


def mkS(sol=(), pairs=None, f090=None, grow=None, steps=1000000):
    arms = {a: {"solves": a in sol, "M1_solved": 5 if a in sol else 0, "n": 10,  # копия автора: поля пула строки 1 (р3 № 1)
                "seeds": list(range(90, 100)), "first090": (f090 or {}).get(a, [None] * 10), "still_growing": (grow or {}).get(a, 0)} for a in ALL}
    pr = {f"{x}−{y}": {"M1_only_first": 0, "M1_only_second": 0, "M2": list(ZERO)} for x, y in PAIRS}
    for k, v in (pairs or {}).items(): pr[k] = dict(pr[k], **v)
    return {"steps": steps, "arms": arms, "pairs": pr}
T = lambda **k: RD.table(mkS(**k))

# 1. опоры и задания (R14–R18): «Добавки — те, что ускоряют свою опору; в тест — их задания» (строка 1)
r_own, r_alien = {}, {}
for x, (j, b) in ADD.items():
    f = {x: [100000] * 10, b: [300000] * 10}          # x дошла до 0,9 на 2 точки раньше своей опоры у 10 сидов; прочие не дошли
    t = T(sol={"base", "base2", "base3"}, f090=f); r_own[x] = (t["rows"], t["faster"], t["jobs"])  # копия автора: строка 1 — пул 15 из 30
    f = {a: [300000] * 10 for a in ALL}; f[x] = [100000] * 10; f[b] = [100000] * 10   # своя опора — вместе с x; чужие базы и прочие — позже
    t = T(sol={"base"}, f090=f); r_alien[x] = t["faster"]
chk("1 строка 1: каждая из 9 добавок, ускорившая свою опору (базу своего задания, README §3), — в «ускоряют», её задание — в тест",
    all(v == ([1, "10ч"], [x], [ADD[x][0]]) for x, v in r_own.items()))  # копия автора: строка 1 не закрывает; строк о добавках нет — 10ч
chk("1б добавка не «ускоряет», если раньше она лишь чужой базы или другой ветви своего задания, а своей опоры — нет", all(v == [] for v in r_alien.values()))

# 2. «ускоряет» — раньше, а не позже (R40)
fl = [RD.faster(mkS(f090={"reg": [300000] * 10, "base": [100000] * 10}), "reg", "base"),
      RD.faster(mkS(f090={"think": [500000] * 10, "base2": [100000] * 10}), "think", "base2")]
t = T(sol={"base", "base2", "base3"}, f090={a: ([500000] * 10 if a in ADD else [100000] * 10) for a in ALL})  # копия автора: пул 15 из 30
chk("2 «ускоряет»: X дошла до 0,9 позже опоры на 2 и на 8 точек у всех 10 сидов — нет; в строке 1 все добавки позже своих опор — «ускоряют» пусто, заданий нет",
    fl == [False, False] and t["rows"] == [1, "10ч"] and t["faster"] == [] and t["jobs"] == [])  # копия автора: строка 1 не закрывает

# 3. строка 11 (R42): «по М1 разница на ≥ 2 сида или интервал М2 не задевает 0» — в обе стороны, для base2 и base3
mc = [T(pairs={"base2−base": {"M2": UP}})["machines"], T(pairs={"base3−base": {"M2": UP}})["machines"], T(pairs={"base2−base": {"M2": DN}})["machines"],
      T(pairs={"base2−base": {"M2": [.01, 0., .02]}})["machines"]]
chk("3 строка 11: интервал М2 base2 − base (base3 − base) целиком выше 0 — да; ниже 0 — да; нижняя граница ровно 0 — нет",
    mc == [["base2"], ["base3"], ["base2"], []])

# 4. λ теста (R58, R61): «по прямым разностям своей машины: сначала М1 (решил только первый минус только второй)»; «интервалы … по разные стороны от 0 — обе λ»
l1 = T(pairs={"reg−base": {"M1_only_first": 3}, "reg−regshuf": {"M2": DN}, "reg1−base3": {"M1_only_first": 4}, "reg1−regshuf1": {"M2": UP}})
l2 = T(pairs={"reg−base": {"M1_only_first": 4, "M1_only_second": 2, "M2": UP}, "reg1−base3": {"M1_only_first": 3}})
l3 = T(pairs={"reg−base": {"M1_only_first": 3}, "reg1−base3": {"M1_only_first": 5, "M1_only_second": 2, "M2": UP}})
chk("4 λ: интервалы reg − regshuf (ниже 0) и reg1 − regshuf1 (выше 0) по разные стороны — обе λ, задания A и C", l1["lam"] == [.3, 1.] and l1["jobs"] == ["A", "C"])
chk("4б λ по М1 «только первый минус только второй»: reg − base 4:2 (2) против reg1 − base3 3:0 (3) — λ 1; 3:0 (3) против 5:2 (3) — ничья, по точке М2 (0 против 0,05) — λ 1",
    l2["lam"] == [1.] and l2["jobs"] == ["C"] and l3["lam"] == [1.])
l4 = T(pairs={"reg−base": {"M1_only_first": 3}, "reg−regshuf": {"M2": [.02, -.03, .07]}, "reg1−base3": {"M1_only_first": 4}, "reg1−regshuf1": {"M2": [-.02, -.07, .03]}})
chk("4в λ: точки М2 reg − regshuf (0,02) и reg1 − regshuf1 (−0,02) разного знака, но оба интервала задевают 0 — не «расходятся»: λ по М1 (3 против 4) — λ 1 "
    "(второй заход р3, мой S06: до р2 «расходятся» решалось по точкам)", l4["lam"] == [1.] and l4["jobs"] == ["C"])

# 5. строка 5 (R68): «think − base2, think − thinkpre и think − endmark — все помогают»; без think − thinkpre — 5н
b5 = [T(pairs={"think−base2": {"M2": UP}, "think−endmark": {"M2": UP}}), T(pairs={"think−base2": {"M2": UP}, "think−thinkpre": {"M2": UP}, "think−endmark": {"M2": UP}})]
chk("5 строка 5 — только при всех трёх разностях think; think − base2 и think − endmark без think − thinkpre — 5н (задание B)",
    b5[0]["rows"] == ["5н"] and b5[0]["jobs"] == ["B"] and b5[1]["rows"] == [5])


# 6–7. через summary() по поддельным жизням: «решает» — М1 ≥ 5 из 10 у каждой ветви; строка 1 — от любой из трёх баз (R45, R87); печать (R84–R86)
def life(arm, seed, acc7, c7=None, steps=1000000):
    lam = 1. if arm in ("reg1", "regshuf1", "regb1") else .3 if arm in ("reg", "regshuf", "regb") else 0.
    pts = list(range(steps // 20, steps + 1, steps // 20)); c7 = c7 or [.3] * len(pts)
    return {"arm": arm, "seed": seed, "steps": steps, "lam": lam, "mseed": 3240,
            "final": {**{f"acc{L}": .5 for L in (1, 2, 3, 4, 5, 6, 10, 13)}, "acc7": acc7}, "guess": {f"guess{L}": .1 for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)},
            "curve": [{"step": s, "acc5": .5, "acc7": v, "acc10": .3} for s, v in zip(pts, c7)],
            "probe": {**{f"a{k}": {"acc": .5, "major": .1} for k in range(7)}, "bmod7": {"acc": .15, "major": .15}},
            "data_hash": seed * 11, "init_hash": seed * 5., "seconds": 1.}
def lives(acc=None, curves=None):
    return {(a, s): life(a, s, (acc or {}).get((a, s), .3), (curves or {}).get((a, s))) for a in ALL for s in range(90, 100)}
sv = {}
for a in ALL:
    S5 = RD.summary(lives({(a, s): .95 for s in range(90, 95)})); S4 = RD.summary(lives({(a, s): .95 for s in range(90, 94)}))
    sv[a] = (S5["arms"][a]["solves"], S4["arms"][a]["solves"], S5["table"]["rows"] if a in ("base", "base2", "base3") else None,
             S4["table"]["rows"] if a in ("base", "base2", "base3") else None)
chk("6 «решает» (М1 ≥ 5 из 10) — у каждой из 12 ветвей: 5 решённых сидов — да, 4 — нет", all(v[0] is True and v[1] is False for v in sv.values()))
# копия автора: 6б под строку 1 по пулу трёх опор (р3 № 1) — через summary: 5 + 5 + 5 — да; 5 + 5 + 4 — нет; 10 у одной и 5 у другой — да (каждая опора в пуле)
p6 = {}
for b in ("base", "base2", "base3"):
    o1, o2 = [x for x in ("base", "base2", "base3") if x != b]
    acc15 = {**{(x, s): .95 for x in ("base", "base2", "base3") for s in range(90, 95)}}
    acc14 = {**{(x, s): .95 for x in (o1, o2) for s in range(90, 95)}, **{(b, s): .95 for s in range(90, 94)}}
    acc10 = {**{(b, s): .95 for s in range(90, 100)}, **{(o1, s): .95 for s in range(90, 95)}}
    p6[b] = [RD.summary(lives(a_))["table"] for a_ in (acc15, acc14, acc10)]
chk("6б строка 1 — пул опор (копия автора, р3 № 1): 5 + 5 + 5 из 30 — да; у каждой опоры 4 вместо 5 (14 из 30) — нет; 10 у каждой опоры и 5 у другой — да",
    all(t_[0]["row1"] and 1 in t_[0]["rows"] and not t_[1]["row1"] and 1 not in t_[1]["rows"] and t_[2]["row1"] and t_[2]["pool"] == [15, 30] for t_ in p6.values()))
up9 = [.3] + [.95] * 19; up5 = [.3] * 5 + [.95] * 15; grow = [.3] * 19 + [.4]   # think дошла до 0,9 на шаге 100 000, base2 — на 300 000; regb1 растёт в конце
L = lives({**{("base", s): .95 for s in range(90, 100)}, **{("base2", s): .95 for s in range(90, 95)}},  # копия автора: пул 10 + 5 = 15 из 30
          {**{("think", s): up9 for s in range(90, 100)}, **{("base2", s): up5 for s in range(90, 100)}, **{("regb1", s): grow for s in range(90, 100)}})
S = RD.summary(L); t = S["table"]; line = next((l for l in RD.show(S).splitlines() if l.startswith("таблица исходов")), "")
chk("7 через summary: строка 1 (копия автора: пул 15 из 30), «ускоряют» [think], задания [B], обрыв [regb1], строка 11 [base2, base3]",
    t["rows"] == [1, "10о"] and t["faster"] == ["think"] and t["jobs"] == ["B"] and t["breaks"] == ["regb1"] and t["machines"] == ["base2", "base3"])  # копия автора: строк о добавках нет, обрыв regb1 — 10о
chk("7б печать строки таблицы несёт «ускоряют» (think), обрыв (regb1) и строку 11 (base2, base3), а не пустые списки и не «нет»",
    "'think'" in line and "'regb1'" in line and "'base2'" in line and "'base3'" in line)

# --- р4 проверяющего (reviewer/rounds/2026-12-16_REG32-01_4): мои живые мутанты правок ea093902 — U36, U21, U47, U96.
# 8. «ускоряет» — направление (U36 «раньше или позже — всё равно» жил: проверка 2 стала пустой, когда р3 № 5 добавил встречную проверку —
#    «все позже» отсекает и она). README §5: «X дошла раньше на ≥ 2 точки … у ≥ 4 сидов, а позже на ≥ 2 точки — не больше чем у 1».
f8 = {"reg": [100000] * 3 + [500000] + [None] * 6, "base": [300000] * 4 + [None] * 6}    # раньше на 4 точки у 3 сидов, позже на 4 у 1
f8b = {"reg": [100000] * 4 + [500000] + [None] * 5, "base": [300000] * 5 + [None] * 5}   # раньше у 4, позже у 1
t8 = T(sol={"base", "base2", "base3"}, f090=f8); t8b = T(sol={"base", "base2", "base3"}, f090=f8b)
chk("8 (р4, U36) «ускоряет»: раньше у 3 сидов и позже у 1 — нет (раньше < 4), при строке 1 заданий нет; раньше у 4 и позже у 1 — да, задание A",
    not RD.faster(mkS(f090=f8), "reg", "base") and t8["faster"] == [] and t8["jobs"] == []
    and RD.faster(mkS(f090=f8b), "reg", "base") and t8b["faster"] == ["reg"] and t8b["jobs"] == ["A"])
# 9. «кандидат» по М1 (U21): README §5 — «решённых только X на ≥ 3 больше, чем только Y»; «решает» без перевеса 3 — не в счёт
c9 = [RD.m1_cand(a_, b_) for a_, b_ in ((5, 3), (6, 4), (5, 4), (6, 3), (7, 3), (5, 2))]
t9 = [T(pairs={"reg−base": {"M1_only_first": 5, "M1_only_second": 3}})["rows"], T(pairs={"reg−base": {"M1_only_first": 6, "M1_only_second": 3}})["rows"]]
chk("9 (р4, U21) «кандидат»: 5:3, 6:4, 5:4 — нет; 6:3, 7:3, 5:2 — да; reg − base 5:3 — строки голов нет (10п), 6:3 — 2н при λ 0,3",
    c9 == [False, False, False, True, True, True] and t9 == [["10п"], [("2н", .3)]])
# 10. λ голов a (U47): README §5 — «если головы a сработали при одной λ — она»; строка 4 другой λ даёт только λ головы b и её задание
t10 = T(pairs={"reg−base": {"M2": UP}, "reg1−base3": {"M1_only_first": 2}, "regb1−reg1": {"M2": UP}})
chk("10 (р4, U47) головы a только при λ 0,3, строка 4 только при λ 1 (reg1 − base3 2:0 — не кандидат): λ голов a [0,3], λ головы b [1], задания A и C",
    t10["rows"] == [("2н", .3), (4, 1.)] and t10["lam"] == [.3] and t10["lam_b"] == [1.] and t10["jobs"] == ["A", "C"])
# 11. печать строки 1 (U96): «да» — только при пуле ≥ 15 из 30 (README §5, строка 1)
def tline(S_): return next((l for l in RD.show(S_).splitlines() if l.startswith("таблица исходов")), "")
l0 = tline(RD.summary(lives()))
l14 = tline(RD.summary(lives({**{(x, s): .95 for x in ("base", "base2") for s in range(90, 95)}, **{("base3", s): .95 for s in range(90, 94)}})))
chk("11 (р4, U96) печать строки 1: 15 из 30 — «да»; 14 из 30 и 0 из 30 — «нет»",
    "строка 1 (пул опор): решено 15 из 30 — да" in line and "строка 1 (пул опор): решено 14 из 30 — нет" in l14 and "строка 1 (пул опор): решено 0 из 30 — нет" in l0)
# 12–14. второй заход р4 (мои V10, V13, V15 против моего же патча)
t12 = T(pairs={"regb−reg": {"M2": UP}})
chk("12 (р4, V10) только строка 4 при λ 0,3, голов a нет ни при одной λ: λ голов a [], λ головы b [0,3], задания [A]",
    t12["rows"] == [(4, .3)] and t12["lam"] == [] and t12["lam_b"] == [.3] and t12["jobs"] == ["A"])
t13 = T(sol={"base", "base2", "base3"}, f090={"think": [100000] * 10, "base2": [300000] * 10, "reg1": [100000] * 10, "base3": [300000] * 10})
chk("13 (р4, V13) строка 1, «ускоряют» think и reg1 (разные задания) — в тест оба задания, B и C", t13["faster"] == ["think", "reg1"] and t13["jobs"] == ["B", "C"])
chk("14 (р4, V15) строка 11 (README: «интервал М2 не задевает 0»): base2 − base [−0,01; −0,05; 0,03] — нет (точка ниже 0, интервал задевает 0); [−0,05; −0,09; −0,01] — да",
    T(pairs={"base2−base": {"M2": [-.01, -.05, .03]}})["machines"] == [] and T(pairs={"base2−base": {"M2": DN}})["machines"] == ["base2"])
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
