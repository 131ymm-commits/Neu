"""Самопроверка правки автора по раунду SCHOOL р4, находка 2 (reviewer/rounds/2026-12-16_SCHOOL_4/findings.md; README §8.11):
правило застоя не зависит от пути, которым посчитана сводка.
Запуск из корня: python3 kid/test_school_r4fix.py [--all]   (без --all — до первого провала)
Литералы — из README §8.2 и §8.11 (застой — рост среднего текущего предмета меньше 0,01 на 450 дней жизни, два учебных дня подряд),
из сводок дней школы (gha_out/school_d0*/summary.json: delta, дни мер, решения) и из своих заглушек, а не из проверяемого кода.
 J1. Порог — по дням мер начала и конца: заглушка дня в 300 дней (меры 7414 → 7714), рост 0,008 — порог 0,01 · 300 / 450, не застой;
     с --days 300 и без --days — одно и то же (раньше без --days порог был 0,01 и день считался застоем).
 J2. Журнал — ровно дни 7415 … 7714 по одному: смешанный (3 строки прошлого прогона + 300 новых) — отказ и с --days 303, и без --days;
     пропуск дня, сдвиг на день, повтор дня — отказ; --days 299 при 300 строках — отказ до мер.
 J3. Застой вчера — пересчёт сегодняшним правилом из delta и дней мер вчерашней сводки, а не её булево поле: вчера 300 дней и рост
     0,008 (поле — True) — вчера не застой, смены нет; вчера 450 дней и 0,0095 (поле — False) — застой, смена; вчера 632 дня и 0,0135 —
     застой (порог 0,01404; по сегодняшним 450 дням было бы не так); вчера другой предмет — None, смены нет; заглушка без мер — поле.
     Печать сводки (строка «Смена предмета») — при пересчёте, при поле и без вчерашней сводки.
 J4. Настоящие сводки дней 1–4: у каждой есть меры начала и конца и delta (пересчёт возможен); решения дней 2–4 по новому правилу —
     те же, что записаны: день 2 — не застой, день 3 — застой без смены (вчера не застой), день 4 — застой и смена (вчера — день 3
     пересчёта _v2: рост −0,000417 на 632 днях).
 J5. Шаблон дня: в цикле самопроверок — kid/test_school_r4.py --all (патч проверяющего р4) и kid/test_school_r4fix.py --all."""
import copy, json, os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
tmp = tempfile.mkdtemp(prefix="school_r4fix_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=600)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


STUB = r"""
import copy, json, os, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F
def per(v):
    # все задачи предмета 1 — «точность 4–7 минус угадывание по длинам» = v (угадывание у заглушки 0,1); v < 0,2 — без освоения
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for _ in range(F)]
    for f in SR.SUBJ_CODES[1]: p[f]["acc47"] = .1 + v
    return p
def meas(v, day):
    p = per(v); g = SR.groups(p, F - 1)
    return {"day": day, "stage": F - 1, "H": 210, "subj": 1, "grows": {}, "sd": None, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
def journal(name, days):
    p = os.path.join(sys.argv[2], name); open(p, "w").write("".join(json.dumps(rec(d)) + "\n" for d in days)); return p
SR.sets = lambda seed=16122026: None
def run(lg, **kw):
    try: return SR.summary("A", "B", lg, **kw)["switch"]
    except AssertionError as e: return "отказ: " + str(e)[:60]
"""

# J1–J2. порог по дням мер; журнал ровно по дням мер
q, r = sub(STUB + r"""
MS = {"A": meas(.10, 7414), "B": meas(.108, 7714)}; SR.measure = lambda path, S: copy.deepcopy(MS[path])
good = journal("good.jsonl", range(7415, 7715)); res = {}
w, wo = run(good, life_days=300), run(good)
res["J1"] = [w["stall_threshold"], w["stall_today"], w["life_days"], wo["stall_threshold"], wo["stall_today"], wo["life_days"], round(w["delta"], 12)]
mixed = journal("mixed.jsonl", list(range(7415, 7418)) + list(range(7415, 7715)))
gap = journal("gap.jsonl", [d for d in range(7415, 7715) if d != 7500]); shift = journal("shift.jsonl", range(7416, 7716))
dup = journal("dup.jsonl", [d if d != 7501 else 7500 for d in range(7415, 7715)])
res["J2"] = {"mixed_303": run(mixed, life_days=303), "mixed": run(mixed), "gap": run(gap), "shift": run(shift), "dup": run(dup), "days299": run(good, life_days=299)}
print(json.dumps(res, ensure_ascii=False))
""", {"NOAH_SUBJ": "1"}, tmp)
j1 = q and q["J1"]
check("J1. порог по дням мер: 300 дней, рост 0,008 — порог 0,01·300/450, не застой; с --days 300 и без --days одинаково (дни 300)",
      q is not None and abs(j1[0] - .01 * 300 / 450) < 1e-15 and j1[1] is False and j1[2] == 300 and j1[3:6] == j1[0:3] and abs(j1[6] - .008) < 1e-12,
      q or r.stderr[-400:])
j2 = (q or {}).get("J2") or {}
check("J2. журнал — ровно дни мер: смешанный (с --days 303 и без), пропуск, сдвиг, повтор дня — отказ по дням мер; --days 299 при 300 строках — отказ до мер",
      len(j2) == 6 and all(isinstance(v, str) and v.startswith("отказ") and "журнал не совпадает" in v for k, v in j2.items() if k != "days299")
      and isinstance(j2["days299"], str) and "строки журнала" in j2["days299"], j2 or r.stderr[-400:])

# J3. застой вчера — пересчёт сегодняшним правилом
q, r = sub(STUB + r"""
MS = {"A": meas(.10, 7714), "B": meas(.105, 8164)}; SR.measure = lambda path, S: copy.deepcopy(MS[path])   # сегодня 450 дней, рост 0,005 — застой; освоения нет (0,105 < 0,2)
lg = journal("today.jsonl", range(7715, 8165))
def prev(subj, delta, d0, d1, stored):
    return {"switch": {"subject": subj, "delta": delta, "stall_today": stored, "switch": False}, "start": {"day": d0}, "end": {"day": d1}}
res = {}
for k, pv in (("p300", prev(1, .008, 7414, 7714, True)), ("p450", prev(1, .0095, 7264, 7714, False)), ("p632", prev(1, .0135, 7082, 7714, False)),
              ("other", prev(2, -.01, 7264, 7714, True)), ("stub", {"switch": {"subject": 1, "stall_today": True}}), ("none", None)):
    o = SR.summary("A", "B", lg, prev=pv); s = o["switch"]; res[k] = [s["stall_today"], s["stall_prev"], s["switch"], s["stall_prev_rule"]]
    if k in ("p300", "stub", "none"):   # печать сводки — все три ветви основания (день 6 — первый с пересчётом)
        import io, contextlib; buf = io.StringIO()
        with contextlib.redirect_stdout(buf): SR.show(o)
        res["show_" + k] = [x for x in buf.getvalue().splitlines() if x.startswith("Смена предмета")]
print(json.dumps(res, ensure_ascii=False))
""", {"NOAH_SUBJ": "1"}, tmp)
ok3 = q is not None and all(q[k][0] is True for k in q if not k.startswith("show_"))
if ok3:
    r300, r450, r632 = q["p300"][3], q["p450"][3], q["p632"][3]
    ok3 = (q["p300"][1:3] == [False, False] and r300["from"] == "пересчёт" and r300["days"] == 300 and abs(r300["threshold"] - .01 * 300 / 450) < 1e-15
           and r300["stored"] is True and abs(r300["delta"] - .008) < 1e-15
           and q["p450"][1:3] == [True, True] and r450["days"] == 450 and r450["stored"] is False
           and q["p632"][1:3] == [True, True] and r632["days"] == 632 and abs(r632["threshold"] - .01 * 632 / 450) < 1e-15
           and q["other"][1:] == [None, False, None] and q["none"][1:] == [None, False, None]
           and q["stub"][1:3] == [True, True] and q["stub"][3] == {"from": "поле вчерашней сводки", "stored": True}
           and len(q["show_p300"]) == 1 and "вчера — False (пересчёт: рост +0.008000 против порога 0.00667 на 300 днях; в сводке вчера — True); менять — нет" in q["show_p300"][0]
           and len(q["show_stub"]) == 1 and "вчера — True (поле вчерашней сводки); менять — да" in q["show_stub"][0]
           and len(q["show_none"]) == 1 and "вчера — None; менять — нет" in q["show_none"][0])
check("J3. застой вчера — пересчёт: 300 дней и 0,008 (поле True) — не застой, смены нет; 450 и 0,0095 (поле False) — застой, смена;"
      " 632 и 0,0135 — застой по порогу 0,01404, смена; другой предмет и без prev — None; заглушка без мер — поле; печать — все три ветви основания",
      ok3, q or r.stderr[-400:])

# J4. настоящие сводки дней 1–4: пересчёт возможен; решения дней 2–4 по новому правилу — как записаны
q, r = sub(r"""
import json, os, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
G = lambda n: json.load(open(os.path.join(sys.argv[2], "gha_out", n, "summary.json"), encoding="utf-8"))
S = {n: G(n) for n in ("school_d01_v2", "school_d02", "school_d03", "school_d03_v2", "school_d04")}
res = {"fields": {n: ["day" in o["start"], "day" in o["end"], (o.get("switch") or {}).get("delta") is not None] for n, o in S.items()}}
for day, prev in (("school_d02", "school_d01_v2"), ("school_d03", "school_d02"), ("school_d04", "school_d03_v2")):
    o = S[day]; s = SR.switch(o["start"], o["end"], S[prev], o["end"]["day"] - o["start"]["day"])
    res[day] = {"new": [s["stall_today"], s["stall_prev"], s["switch"], s["stall_prev_rule"]["days"]],
                "stored": [o["switch"]["stall_today"], o["switch"]["stall_prev"], o["switch"]["switch"]]}
print(json.dumps(res, ensure_ascii=False))
""", {"NOAH_SUBJ": "1"}, ROOT)
check("J4. настоящие сводки: у дней 1–4 есть дни мер и delta; по новому правилу день 2 — не застой (вчера 649 дней, не застой), день 3 — застой без смены"
      " (вчера 493 дня, не застой), день 4 — застой и смена (вчера — день 3 _v2: 632 дня, застой); совпадает с записанным",
      q is not None and all(v == [True, True, True] for v in q["fields"].values())
      and q["school_d02"]["new"] == [False, False, False, 649] and q["school_d03"]["new"] == [True, False, False, 493]
      and q["school_d04"]["new"] == [True, True, True, 632] and all(q[d]["new"][:3] == q[d]["stored"] for d in ("school_d02", "school_d03", "school_d04")),
      q or r.stderr[-400:])

# J5. шаблон дня: две новые самопроверки в цикле
tpl = [x for x in open(os.path.join(ROOT, "docs/school/jobs/school_day.sh"), encoding="utf-8").read().split("\n") if not x.startswith("#")]
i_for = [i for i, x in enumerate(tpl) if x.startswith("for t in ")]
loop = " ".join(tpl[i_for[0]:i_for[0] + 4]) if len(i_for) == 1 else ""
loop = loop[:loop.find("; do") + 4] if "; do" in loop else ""
check("J5. шаблон: в цикле самопроверок — kid/test_school_r4.py --all и kid/test_school_r4fix.py --all (и прежние три р3)",
      all(t in loop for t in ('"kid/test_school_r4.py --all"', '"kid/test_school_r4fix.py --all"', '"kid/test_school_r3.py --all"',
                              '"kid/test_school_retry_r3.py"', '"kid/test_school_r3fix.py --all"')), loop[:400])

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
