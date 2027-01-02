"""SCHOOL р2: сверка чисел журнала школы (docs/school/journal.md, дни 1 и 2) с json сводок и журналами дней.
Запуск из корня: PYTHONDONTWRITEBYTECODE=1 python3 reviewer/rounds/2026-12-16_SCHOOL_2/verify_journal.py
Пишет verify_journal.json рядом. Числа журнала — литералы ниже (переписаны из journal.md), сверка — по округлению, как они записаны."""
import gzip, json, os
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
D = os.path.dirname(os.path.abspath(__file__))
J = lambda p: json.load(open(os.path.join(ROOT, p)))
d1, v2, d2 = J("gha_out/school_d01/summary.json"), J("gha_out/school_d01_v2/summary.json"), J("gha_out/school_d02/summary.json")
log1 = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "gha_out/school_d01/log.jsonl.gz"), "rt")]
log2 = [json.loads(x) for x in gzip.open(os.path.join(ROOT, "gha_out/school_d02/log.jsonl.gz"), "rt")]
OLD, MM, S1 = range(24), range(24, 29), range(29, 35)
rows = []


def chk(what, got, want, nd=4):
    ok = (round(got, nd) == round(want, nd)) if isinstance(want, float) else (got == want)
    rows.append({"что": what, "json": got, "журнал": want, "совпадает": bool(ok)})


# ---------- день 1 ----------
chk("д1 дни", d1["days"], [5641, 6289]); chk("д1 число дней", d1["days"][1] - d1["days"][0] + 1, 649)
chk("д1 рост H", d1["grows_today"][0]["kid"]["H"], 210)
chk("д1 max|dP| (1,3e-6)", float(f"{d1['grows_today'][0]['kid']['maxdP']:.1e}"), 1.3e-6, 7)
u = v2["unlocks"]
chk("д1 открытий", len(u), 6); chk("д1 последнее открытие", u[-1]["day"], 5681)
chk("д1 причины", [x["reason"] for x in u], ["освоение", "освоение", "освоение", "срок", "срок", "освоение"])
chk("д1 урок 32 открыт при (точность ступени 31)", u[3]["acc"], .726, 3); chk("д1 урок 33 открыт при (ступень 32)", u[4]["acc"], .507, 3)
chk("д1 последняя ступень", [v2["last_stage"]["first_day"], v2["last_stage"]["days"]], [5682, 608])
a, b = v2["start"]["kid"]["groups"], v2["end"]["kid"]["groups"]
chk("д1 предмет 1 4–7 начало", a["subj1"]["acc47"], .1252); chk("д1 предмет 1 4–7 конец", b["subj1"]["acc47"], .8358)
chk("д1 угадывание слитое", b["subj1"]["guess47"], .2800)
chk("д1 прежние 10 цифр", [round(a["old"]["acc10"], 4), round(b["old"]["acc10"], 4), round(b["old"]["guess10"], 4)], [.9658, .9619, .4297])
chk("д1 матрицы 4–7", [round(a["mm"]["acc47"], 4), round(b["mm"]["acc47"], 4), round(b["mm"]["guess47"], 4)], [.549, .5835, .1378])
chk("д1 самообман", [round(a["self_open"], 4), round(b["self_open"], 4)], [.0032, .0033])
pe = v2["end"]["kid"]["per"]
want1 = {29: (.945, .250, .700, .150), 30: (.965, .346, .697, .250), 31: (.830, .484, .370, .380), 32: (.350, .3125, .177, .120),
         33: (.926, .203, .580, .180), 34: (.999, .261, .843, .173)}
for f, w in want1.items():
    got = (round(pe[f]["acc47"], 3), round(pe[f]["guess47_len"], 4 if f == 32 else 3), round(pe[f]["acc10"], 3), round(pe[f]["guess10"], 3))
    chk(f"д1 задача {f}", list(got), list(w))
gp = v2["gate_phone"]
chk("д1 Г4 разность задачи 32", pe[32]["acc47"] - pe[32]["guess47_len"], .0375); chk("д1 среднее предмета над угадыванием по длинам", b["subj1"]["over_len"], .5265)
chk("д1 худшая прежняя (17 — (a+b) mod 9)", [gp["worst_old10_task"], round(gp["worst_old10_drop"], 4)], [17, .0433])
pr = v2["start"]["kid"]["per"]; wm = max(MM, key=lambda f: pr[f]["acc47"] - pe[f]["acc47"])
chk("д1 худшая матрица [1][1] 0,9975 → 0,945", [wm, round(pr[wm]["acc47"], 4), round(pe[wm]["acc47"], 4), round(gp["worst_mm47_drop"], 4)], [28, .9975, .945, .0525])
chk("д1 знаковый самообман", gp["self_open_signed"], -.0047)
chk("д1 смена: нет, рост 0,7106", [v2["switch"]["switch"], round(v2["switch"]["delta"], 4)], [False, .7106])
t0, t1 = v2["start"]["twin"]["groups"], v2["end"]["twin"]["groups"]
chk("д1 близнец", [round(t1["subj1"]["acc47"], 4), round(t0["old"]["acc10"], 4), round(t1["old"]["acc10"], 4), round(t1["self_open"], 4)], [.7915, .9361, .9213, .0131])
chk("д1 прежнее −0,0039, матрицы +0,0345", [round(b["old"]["acc10"] - a["old"]["acc10"], 4), round(b["mm"]["acc47"] - a["mm"]["acc47"], 4)], [-.0039, .0345])
# «к дню 5695 (54-й день) четыре задачи 0,85 и выше» — точка хода дня n//12
c = v2["curve"]; i5695 = [x["day"] for x in log1].index(5695)
chk("д1 день 5695: индекс в журнале (0 — первый день)", i5695, 54)
chk("д1 день 5695: задач предмета 1 ≥ 0,85", sum(v >= .85 for v in log1[i5695]["kid"]["per"][29:35] for v in [v["acc"]]), 4)
chk("д1 задача 32 (1–7, учитель) в 5695 и 6289", [round(log1[i5695]["kid"]["per"][32]["acc"], 2), round(log1[-1]["kid"]["per"][32]["acc"], 2)], [.50, .54])
# поля прежней сводки в пересчёте
same = all(json.dumps(d1[k], sort_keys=True) == json.dumps(v2[k], sort_keys=True) for k in ("days", "unlocked", "grows_today", "forgetting_last", "curve", "gate"))
chk("д1 пересчёт: прежние поля верхнего уровня тождественны", same, True)

# ---------- день 2 ----------
chk("д2 дни", [d2["days"][0], d2["days"][1], d2["days"][1] - d2["days"][0] + 1], [6290, 6782, 493])
chk("д2 все на последней ступени", all(r["stage"] == 34 for r in log2) and d2["last_stage"]["days"] == 493, True)
chk("д2 роста нет, H", [d2["grows_today"], d2["end"]["H"]], [[], 210])
a2, b2, r2 = d2["start"]["kid"]["groups"], d2["end"]["kid"]["groups"], d2["ref_measure"]["kid"]["groups"]
chk("д2 предмет 1 4–7 начало/конец/опора/угадывание", [round(a2["subj1"]["acc47"], 4), round(b2["subj1"]["acc47"], 4), round(r2["subj1"]["acc47"], 4), round(b2["subj1"]["guess47"], 4)], [.8358, .884, .1252, .28])
chk("д2 над угадыванием по длинам: среднее/минимум начало и конец", [round(a2["subj1"]["over_len"], 4), round(a2["subj1"]["min_over_len"], 4), round(b2["subj1"]["over_len"], 4), round(b2["subj1"]["min_over_len"], 4)],
    [.5265, .0375, .5746, .0488])
chk("д2 прежние 10 цифр начало/конец/опора/угадывание", [round(a2["old"]["acc10"], 4), round(b2["old"]["acc10"], 4), round(r2["old"]["acc10"], 4), round(b2["old"]["guess10"], 4)], [.9619, .9601, .9658, .4297])
chk("д2 матрицы", [round(a2["mm"]["acc47"], 4), round(b2["mm"]["acc47"], 4), round(r2["mm"]["acc47"], 4), round(b2["mm"]["guess47"], 4)], [.5835, .605, .549, .1378])
chk("д2 самообман", [round(a2["self_open"], 4), round(b2["self_open"], 4)], [.0033, .0022])
pe2, pr2 = d2["end"]["kid"]["per"], d2["ref_measure"]["kid"]["per"]
want2 = {29: (.996, .250, .727, .150), 30: (.994, .346, .830, .250), 31: (.984, .484, .560, .380), 32: (.361, .3125, .253, .120),
         33: (.974, .203, .633, .180), 34: (.995, .261, .827, .173)}
for f, w in want2.items():
    got = (round(pe2[f]["acc47"], 3), round(pe2[f]["guess47_len"], 4 if f == 32 else 3), round(pe2[f]["acc10"], 3), round(pe2[f]["guess10"], 3))
    chk(f"д2 задача {f}", list(got), list(w))
g2 = d2["gate_phone"]
chk("д2 ворота v2: Г4 не пройден, остальные пройдены", [v for _, v in g2["checks"].items()], [True, True, True, False, True])
chk("д2 Г4 задача 32 разность", pe2[32]["acc47"] - pe2[32]["guess47_len"], .0488)
chk("д2 худшая прежняя (12 — a mod 11) 0,9533 → 0,8933, потеря 0,06", [g2["worst_old10_task"], round(pr2[12]["acc10"], 4), round(pe2[12]["acc10"], 4), round(g2["worst_old10_drop"], 4)], [12, .9533, .8933, .06])
wm2 = max(MM, key=lambda f: pr2[f]["acc47"] - pe2[f]["acc47"])
chk("д2 худшая матрица [1][1] 0,9975 → 0,935", [wm2, round(pr2[wm2]["acc47"], 4), round(pe2[wm2]["acc47"], 4), round(g2["worst_mm47_drop"], 4)], [28, .9975, .935, .0625])
chk("д2 знаковый самообман", g2["self_open_signed"], -.0042)
chk("д2 смена", [d2["switch"]["switch"], d2["switch"]["mastery"], d2["switch"]["stall_today"], d2["switch"]["stall_prev"], round(d2["switch"]["delta"], 4)], [False, False, False, False, .0481])
# проверка учителя (своя выборка): a mod 11 на 10 цифрах по 493 замерам
s12 = np.array([r["kid"]["per"][12]["ood"] for r in log2])
chk("д2 a mod 11 (учитель, 10 цифр): среднее, ст. откл., мин, макс", [round(s12.mean(), 4), round(s12.std(ddof=1), 3), round(s12.min(), 3), round(s12.max(), 3)], [.9225, .041, .653, .99])
# «весь Г1 второй редакции прошёл бы в 357 из 493» — его способ: замеры учителя дня против опоры из сводки
ref10 = np.array([pr2[f]["acc10"] for f in OLD]); refm = r2["old"]["acc10"]
mix = [(np.mean([r["kid"]["per"][f]["ood"] for f in OLD]) >= refm - .02) and max(ref10[i] - r["kid"]["per"][f]["ood"] for i, f in enumerate(OLD)) <= .1 for r in log2]
chk("д2 Г1 по замерам учителя против опоры сводки: прошёл бы", int(sum(mix)), 357)
chk("д2 Г3 по учителю: последний день и максимум", [round(log2[-1]["kid"]["self_deception"], 4), round(max(r["kid"]["self_deception"] for r in log2), 4)], [.0035, .0063])
s1_17 = [np.mean([r["kid"]["per"][f]["acc"] for f in S1]) for r in log2]
chk("д2 предмет 1 по учителю: последние 100 и предыдущие 100 дней", [round(np.mean(s1_17[-100:]), 4), round(np.mean(s1_17[-200:-100]), 4)], [.9214, .92])
s32 = [r["kid"]["per"][32]["acc"] for r in log2]
chk("д2 задача 32 (учитель 1–7): первые и последние 100 дней", [round(np.mean(s32[:100]), 3), round(np.mean(s32[-100:]), 3)], [.554, .563])
dot = [v2["start"]["kid"]["per"][24]["acc47"], v2["end"]["kid"]["per"][24]["acc47"], d2["end"]["kid"]["per"][24]["acc47"]]
chk("Σaₜbₜ 4–7: kid6 → конец д1 → конец д2", [round(x, 4) for x in dot], [.2775, .3812, .4813])
t2s, t2e = d2["start"]["twin"], d2["end"]["twin"]
chk("д2 близнец: предмет 1, задача 31, задача 32 (над угадыванием по длинам), прежние 10 цифр, самообман",
    [round(t2e["groups"]["subj1"]["acc47"], 4), round(t2e["per"][31]["acc47"], 3), round(t2e["per"][32]["acc47"] - t2e["per"][32]["guess47_len"], 4),
     round(t2s["groups"]["old"]["acc10"], 4), round(t2e["groups"]["old"]["acc10"], 4), round(t2e["groups"]["self_open"], 4)], [.8063, .66, -.0275, .9213, .9296, .0172])
# Брайер Ш1 (первая редакция, исходы по полю gate дня 1) и Ш2 (gate_phone и switch дня 2)
g1 = d1["gate"]["checks"]; o1 = [list(g1.values())[3], list(g1.values())[0], list(g1.values())[1], list(g1.values())[2], d1["gate"]["pass"]]
p1 = [.7, .65, .6, .85, .35]; chk("Ш1-2…Ш1-6 исходы", [int(x) for x in o1], [1, 1, 1, 1, 1])
chk("Ш1 Брайер", float(np.mean([(p - o) ** 2 for p, o in zip(p1, o1)])), .1635)
o2 = [int(pe2[32]["acc47"] - pe2[32]["guess47_len"] >= .05), int(list(g2["checks"].values())[0]), int(list(g2["checks"].values())[1]), int(list(g2["checks"].values())[2]), int(d2["switch"]["mastery"])]
p2 = [.45, .75, .7, .9, .2]; chk("Ш2 исходы", o2, [0, 1, 1, 1, 0]); chk("Ш2 Брайер", float(np.mean([(p - o) ** 2 for p, o in zip(p2, o2)])), .081, 3)
bad = [r for r in rows if not r["совпадает"]]
json.dump({"rows": rows, "mismatches": bad}, open(os.path.join(D, "verify_journal.json"), "w"), ensure_ascii=False, indent=1)
print(f"сверок {len(rows)}, расхождений {len(bad)}")
for r in bad: print("  РАСХОЖДЕНИЕ:", r)
