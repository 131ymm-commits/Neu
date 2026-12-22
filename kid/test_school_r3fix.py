"""Самопроверка правок автора по раунду SCHOOL р3 (находки 1, 6, 7, 8, 10, 11; reviewer/rounds/2026-12-16_SCHOOL_3/findings.md; README §8.11).
Запуск из корня: python3 kid/test_school_r3fix.py [--all]   (без --all — до первого провала)
Литералы — из README §8.1, §8.2, §8.11 (пороги 0,2 / 0,05 / 0,02 / 0,1; застой 0,01 на 450 дней жизни), из находки 1 и расчёта
проверяющего (reviewer/rounds/2026-12-16_SCHOOL_3/teacher_replay.json: n [11, 20, 2], UCB [0,6920; 0,6485; 0,5567] → рычаг 0,4)
и из meta.json дней школы, а не из проверяемого кода.
 H1. Учитель (№ 1): снятие награды перехода дня 1 на meta.json конца дня 3 — n, r, no_reward, пометка, рычаг 0,4; повторный вызов
     ничего не меняет; meta kid6 (переход 23 → 24, 4708 дней — до школы) не трогается.
 H2. Учитель в жизни: один день (KID_DAY 64) с состояния конца дня 3 при NOAH_SUBJ=1 — снятие есть; без NOAH_SUBJ на kid6 с подложенной
     записью ступени 28 (796 дней) — нет, с NOAH_SUBJ=1 на ней же — есть.
 H3. Г4 и на свежих наборах (№ 8): среднее ≥ 0,2 и худшая ≥ 0,05 и там; точные границы во float; свежие наборы чужих кодов не в счёт.
 H4. Г4п по худшей задаче (№ 7): падение задачи прежнего предмета против max(опора, уровень ухода) этой задачи ≤ 0,1; без уровней
     задач — как раньше; проводка уровней задач через --prev (вчера смена — из меры конца вчера; без смены — переносится).
 H5. Застой на 450 дней жизни (№ 6): порог 0,01 · дни / 450; без дней — 0,01; дни и строки журнала расходятся — отказ до мер;
     сводка из командной строки берёт --days.
 H6. Цепочка (№ 10, 11): задание пересчёта прошлого дня без его сводки — расхождение; путь выгрузки только в комментарии, две строки
     SRC или SRC на другой мозг — расхождение; тот же путь в чужом форке или в другой ветке того же репозитория — расхождение
     (арбитр 5, находка B, случай S4: строка 3 phone_brain.txt — адрес репозитория и ветки).
 H7. Шаблон дня: повтор без следов прошлого прогона (rm до копии состояния), сводка с --days "$n" после подсчёта дней, три новые
     самопроверки в цикле задания."""
import copy, gzip, json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state"); D2 = os.path.join(ROOT, "gha_out", "school_d02", "state")
D1 = os.path.join(ROOT, "gha_out", "school_d01", "state"); D3 = os.path.join(ROOT, "gha_out", "school_d03", "state")
tmp = tempfile.mkdtemp(prefix="school_r3fix_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


# H1. Учитель: снятие награды перехода дня 1 (функция, на meta.json настоящих состояний)
q, r = sub(r"""
import copy, json, sys
sys.path.insert(0, sys.argv[1]); import noah
m3 = json.load(open(sys.argv[2])); m6 = json.load(open(sys.argv[3])); T0 = copy.deepcopy(m3["teacher"])
fx = noah.retro_no_reward(m3); T = m3["teacher"]; once = copy.deepcopy(m3)
fx2 = noah.retro_no_reward(m3); k6 = copy.deepcopy(m6); fx6 = noah.retro_no_reward(m6)
h28 = [h for h in T["hist"] if h["stage"] == 28 and h["days"] == 796]; h23 = [h for h in T["hist"] if h["stage"] == 23 and h["days"] == 4708]
print(json.dumps({"n0": T0["n"], "cur0": T0["cur"], "n": T["n"], "dr": [T0["r"][j] - T["r"][j] for j in range(3)], "cur": T["cur"], "arm": T["arms"][T["cur"]],
                  "h28": h28, "h23": h23, "nfix": len(fx), "retro": T.get("retro"), "again": [len(fx2), m3 == once], "k6": [len(fx6), m6 == k6]}))
""", {"NOAH_SUBJ": "1"}, os.path.join(D3, "meta.json"), os.path.join(KID6, "meta.json"))
ucb_rev = [0.6920227161734696, 0.6485302440613852, 0.5566877278211151]  # teacher_replay.json проверяющего, «now_without_day1_reward»
check("H1. учитель: на конце дня 3 снята награда перехода 28 → 29 (796 дней) — n [12, 20, 2] → [11, 20, 2], r рычага 0,4 − 1/796, no_reward и пометка;"
      " UCB как у проверяющего, рычаг 0,6 → 0,4; переход kid6 (23 → 24, 4708 дней) не тронут; повтор и meta kid6 — без изменений",
      q is not None and q["n0"] == [12, 20, 2] and q["cur0"] == 1 and q["n"] == [11, 20, 2] and abs(q["dr"][0] - 1 / 796) < 1e-12 and q["dr"][1:] == [0, 0]
      and q["cur"] == 0 and q["arm"] == .4 and q["nfix"] == 1 and len(q["h28"]) == 1 and q["h28"][0].get("no_reward") is True
      and q["h28"][0].get("retro") == "SCHOOL р3 № 1" and len(q["h23"]) == 1 and "no_reward" not in q["h23"][0]
      and len(q["retro"]) == 1 and q["retro"][0]["cur_before"] == 1 and q["retro"][0]["cur_after"] == 0
      and all(abs(a - b) < 1e-9 for a, b in zip(q["retro"][0]["ucb"], ucb_rev)) and q["again"] == [0, True] and q["k6"] == [0, True], q or r.stderr[-400:])

# H2. Учитель в жизни: проводка через noah.run (один день, KID_DAY 64 — 4 шага обучения)
def life(src, subj, meta_edit=None):
    st = tempfile.mkdtemp(dir=tmp); out = tempfile.mkdtemp(dir=tmp)
    shutil.copy(os.path.join(src, "state.npz"), st); m = json.load(open(os.path.join(src, "meta.json")))
    if meta_edit: meta_edit(m)
    json.dump(m, open(os.path.join(st, "meta.json"), "w"))
    env = dict(ENV, KID_DAY="64", **({"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30", "NOAH_FINAL": "subject"} if subj else {}))
    rr = subprocess.run([sys.executable, "noah.py", "1", out, st, "600"], cwd=HERE, env=env, capture_output=True, text=True, timeout=600)
    return (json.load(open(os.path.join(st, "meta.json")))["teacher"] if rr.returncode == 0 else None), rr


def plant(m):  # подложенная запись: ступень 28 стояла 796 дней, награда 1/796 рычагу 0,4 (как переход дня 1 школы)
    T = m["teacher"]; T["hist"].append({"stage": 28, "arm": .4, "days": 796}); T["n"][0] += 1; T["r"][0] += 1 / 796


t3, r3 = life(D3, True); t6n, r6n = life(KID6, False, plant); t6s, r6s = life(KID6, True, plant)
p6 = json.load(open(os.path.join(KID6, "meta.json")))["teacher"]
h = lambda T: [x for x in T["hist"] if x["stage"] == 28 and x["days"] == 796]
check("H2. учитель в жизни: день с конца дня 3 при NOAH_SUBJ=1 — снятие (n [11, 20, 2], рычаг 0,4); kid6 с подложенной записью ступени 28:"
      " без NOAH_SUBJ — запись и n как были, с NOAH_SUBJ=1 — снята, переход 28 → 29 этого дня (sd 795 + 1 = 796) без награды по правилу № 10, n как у kid6",
      t3 is not None and t3["n"] == [11, 20, 2] and t3["arms"][t3["cur"]] == .4 and len(t3.get("retro", [])) == 1
      and t6n is not None and "no_reward" not in h(t6n)[0] and t6n["n"] == [p6["n"][0] + 1] + p6["n"][1:] and "retro" not in t6n
      and t6s is not None and len(h(t6s)) == 2 and h(t6s)[0].get("no_reward") is True and h(t6s)[0].get("retro") == "SCHOOL р3 № 1"
      and h(t6s)[1].get("no_reward") is True and "retro" not in h(t6s)[1] and t6s["n"] == p6["n"],  # у kid6 sd 795: переход дня — тоже 796 дней
      (t3 and t3["n"], t6n and t6n["n"], t6s and h(t6s), r3.stderr[-200:], r6n.stderr[-200:], r6s.stderr[-200:]))

STUB = r"""
import copy, json, os, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F
def per(s1, s2=None):
    # «точность 4–7 минус угадывание по длинам» задачи: acc47 − guess47_len; s1, s2 — список по задачам предмета или одно число
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for _ in range(F)]
    for k, s in ((1, s1), (2, s2)):
        fs = SR.SUBJ_CODES.get(k, [])
        for i, f in enumerate(fs):
            v = s[i] if isinstance(s, list) else (.5 if s is None else s); p[f]["acc47"] = .1 + v
    return p
def meas(s1, s2=None, stage=None, day=1, sd=None, fresh=None, fcodes=None):
    st = F - 1 if stage is None else stage; p = per(s1, s2); g = SR.groups(p, st)
    m = {"day": day, "stage": st, "H": 210, "subj": 2, "grows": {}, "sd": sd, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
    if fresh is not None: m["kid_fresh"] = {"codes": fcodes or SR.SUBJ_CODES[max(SR.SUBJ_CODES)], "over_len": fresh}
    return m
chk = lambda o, pre: [v for k, v in o["checks"].items() if k.startswith(pre)][0]
def setacc(m, f, acc47):  # задача f: точность 4–7 = acc47 (угадывание по длинам у заглушки — 0,1 = 20/200); группы — заново
    for who in ("kid", "twin"): m[who]["per"][f]["acc47"] = acc47
    g = SR.groups(m["kid"]["per"], m["stage"]); m["kid"]["groups"] = g; m["twin"]["groups"] = g; return m
ex = lambda k, m: k / 800 - m / 200   # точная доля кода: 4–7 по 200 на длину; угадывание по длинам при равных m — m/200
"""

# H3. Г4 и на свежих наборах (NOAH_SUBJ=1: предмет 1 текущий)
q, r = sub(STUB + r"""
ref = meas(-.184); b = meas(.3); res = {}
res["base"] = chk(SR.gate_phone(ref, b), "Г4 ")
res["fresh_ok"] = chk(SR.gate_phone(ref, meas(.3, fresh=[.3] * 6)), "Г4 ")
res["fresh_mean_low"] = chk(SR.gate_phone(ref, meas(.3, fresh=[.1999] * 6)), "Г4 ")
res["fresh_min_low"] = chk(SR.gate_phone(ref, meas(.3, fresh=[.3] * 5 + [.0499])), "Г4 ")
res["fresh_mean_spread"] = chk(SR.gate_phone(ref, meas(.3, fresh=[.35] * 2 + [.1] * 4)), "Г4 ")  # мутант S01: среднее 0,1833 < 0,2 при лучшей 0,35 и худшей 0,1
e20 = ex(376, 54); e05 = ex(240, 50)   # ровно 0,2 и ровно 0,05 в долях кода; во float — чуть меньше
res["floats"] = [e20 < .2, e05 < .05, float(np.mean([e20] * 6)) < .2]
res["fresh_edge"] = [chk(SR.gate_phone(ref, meas(.3, fresh=[e20] * 6)), "Г4 "), chk(SR.gate_phone(ref, meas(.3, fresh=[.4] * 5 + [e05])), "Г4 ")]
res["foreign"] = chk(SR.gate_phone(ref, meas(.3, fresh=[.0] * 6, fcodes=[0] * 6)), "Г4 ")
res["field"] = SR.gate_phone(ref, meas(.3, fresh=[.3] * 5 + [.1]))["fresh_over_len"]; res["field_none"] = SR.gate_phone(ref, b)["fresh_over_len"]
print(json.dumps(res))
""", {"NOAH_SUBJ": "1"})
check("H3. Г4 и на свежих наборах: без них — как раньше; среднее 0,1999, среднее 0,1833 при лучшей 0,35 или худшая 0,0499 на свежих — не пройден;"
      " ровно 0,2 и ровно 0,05 (во float чуть меньше) — пройден; свежие наборы чужих кодов — не в счёт; поле fresh_over_len",
      q is not None and q["base"] is True and q["fresh_ok"] is True and q["fresh_mean_low"] is False and q["fresh_min_low"] is False
      and q["fresh_mean_spread"] is False
      and q["floats"] == [True, True, True] and q["fresh_edge"] == [True, True] and q["foreign"] is True
      and abs(q["field"]["mean"] - (1.5 + .1) / 6) < 1e-12 and abs(q["field"]["min"] - .1) < 1e-12 and q["field_none"] is None, q or r.stderr[-400:])

# H4. Г4п по худшей задаче (NOAH_SUBJ=2: предмет 1 — прежний, предмет 2 — текущий) и проводка через --prev
q, r = sub(STUB + r"""
ref = meas(-.184); res = {}
L = {"1": .57}; LT = {"1": [.57] * 6}
res["even"] = chk(SR.gate_phone(ref, meas(.55), L, LT), "Г4п")
res["collapse"] = [chk(SR.gate_phone(ref, meas([.65] * 5 + [.05]), L, LT), "Г4п"), chk(SR.gate_phone(ref, meas([.65] * 5 + [.05]), L), "Г4п")]
f6 = SR.SUBJ_CODES[1][5]; lt6 = 403 / 800 - 20 / 200; LTe = {"1": [.5] * 5 + [lt6]}; Le = {"1": (2.5 + lt6) / 6}   # уход: задача 6 — 403/800 − 20/200
b_edge = setacc(meas([.5] * 6), f6, 323 / 800); b_more = setacc(meas([.5] * 6), f6, 323 / 800 - .0001)  # сейчас: 323/800 − 20/200 — ровно на 0,1 ниже
res["edge_float"] = lt6 - (323 / 800 - 20 / 200) > .1
res["edge"] = [chk(SR.gate_phone(ref, b_edge, Le, LTe), "Г4п"), chk(SR.gate_phone(ref, b_more, Le, LTe), "Г4п")]
ref_hi = meas([.3] * 5 + [.9]); L2 = {"1": .3}; LT2 = {"1": [.3] * 6}
res["ref_task"] = [chk(SR.gate_phone(ref_hi, meas([.45] * 5 + [.75]), L2, LT2), "Г4п"), chk(SR.gate_phone(ref_hi, meas([.45] * 5 + [.85]), L2, LT2), "Г4п")]
res["drop_field"] = SR.gate_phone(ref, meas([.65] * 5 + [.05]), L, LT)["prev_subj_task_drop"]
MS = {"A": meas(.4, day=10), "R": meas(-.184, stage=28, day=1), "B": meas(.55, day=20)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_h4.jsonl")
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d)) for d in range(11, 21)) + "\n")
ye = meas([.6, .6, .6, .6, .6, .3], day=10)
o1 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 1, "switch": True, "stall_today": True}, "end": ye})
o2 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 2, "switch": False}, "end": ye, "subjects_left": {"1": .55}, "subjects_left_tasks": {"1": [.55] * 6}})
o3 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 1, "switch": True}, "end": {"kid": {"groups": {"subj1": {"over_len": .55}}}}})
res["wire"] = [o1["subjects_left_tasks"], o2["subjects_left_tasks"], o3["subjects_left_tasks"], o1["gate_phone"]["prev_subj_task_drop"]]
print(json.dumps(res))
""", {"NOAH_SUBJ": "2"}, tmp)
w = q["wire"] if q else None
check("H4. Г4п по худшей задаче: ровное падение — пройден; одна задача 0,57 → 0,05 при среднем на полу — не пройден (без уровней задач —"
      " пройден, как раньше); падение ровно 0,1 (во float чуть больше) — пройден, 0,1001 — нет; уровень задачи — max(опора, уход): задача опоры"
      " 0,9 → 0,75 — не пройден, → 0,85 — пройден; проводка: вчера смена — уровни задач из меры конца вчера; без смены — переносятся; без per — нет",
      q is not None and q["even"] is True and q["collapse"] == [False, True] and q["edge_float"] is True and q["edge"] == [True, False]
      and q["ref_task"] == [False, True] and abs(q["drop_field"]["1"] - .52) < 1e-9
      and all(abs(a - b) < 1e-12 for a, b in zip(w[0].get("1", []), [.6, .6, .6, .6, .6, .3])) and len(w[0].get("1", [])) == 6
      and w[1] == {"1": [.55] * 6} and w[2] == {} and abs(w[3]["1"] - (.6 - .55)) < 1e-9, q or r.stderr[-400:])

# H5. Застой на 450 дней жизни (NOAH_SUBJ=1)
q, r = sub(STUB + r"""
a = meas(.3); res = {}
st = lambda b, n=None: SR.switch(a, b, None, n)
res["d0095"] = [st(meas(.3095))["stall_today"], st(meas(.3095), 450)["stall_today"], st(meas(.3095), 400)["stall_today"]]
res["thr"] = [st(meas(.3095))["stall_threshold"], st(meas(.3095), 400)["stall_threshold"], st(meas(.3095), 400)["life_days"]]
res["edge"] = [st(meas(.305), 225)["stall_today"], st(meas(.3049), 225)["stall_today"], round(st(meas(.305), 225)["delta"], 15)]
MS = {"A": meas(.3, day=10), "B": meas(.32, day=20)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_h5.jsonl")
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d)) for d in range(11, 21)) + "\n")
res["sum_ok"] = SR.summary("A", "B", lg, life_days=10)["switch"]["life_days"]
try: SR.summary("A", "B", lg, life_days=450); res["mismatch"] = "нет отказа"
except AssertionError: res["mismatch"] = "отказ"
print(json.dumps(res))
""", {"NOAH_SUBJ": "1"}, tmp)
lg2 = os.path.join(tmp, "log2.jsonl"); open(lg2, "w").write(gzip.open(os.path.join(ROOT, "gha_out", "school_d02", "log.jsonl.gz"), "rt").read())
n2 = sum(1 for _ in open(lg2)); js = os.path.join(tmp, "h5.json")
rc = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), D1, D2, lg2, "--days", str(n2), "--json", js], cwd=ROOT,
                    env=dict(ENV, NOAH_SUBJ="1"), capture_output=True, text=True, timeout=1800)
o = json.load(open(js)) if rc.returncode == 0 and os.path.exists(js) else None
rc_bad = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), D1, D2, lg2, "--days", "450"], cwd=ROOT,
                        env=dict(ENV, NOAH_SUBJ="1"), capture_output=True, text=True, timeout=300)
check("H5. застой на 450 дней жизни: рост 0,0095 — застой без дней и при 450, не застой при 400 (порог 0,01·400/450); ровно 0,005 при 225"
      " днях — не застой, 0,0049 — застой; сводка с днями = строкам журнала — поле, иначе отказ; командная строка: --days 493 (день 2) — порог"
      " 0,01·493/450, --days 450 — отказ",
      q is not None and q["d0095"] == [True, True, False] and abs(q["thr"][0] - .01) < 1e-15 and abs(q["thr"][1] - .01 * 400 / 450) < 1e-15
      and q["thr"][2] == 400 and q["edge"][:2] == [False, True] and q["sum_ok"] == 10 and q["mismatch"] == "отказ"
      and n2 == 493 and o is not None and o["switch"]["life_days"] == 493 and abs(o["switch"]["stall_threshold"] - .01 * 493 / 450) < 1e-15
      and rc_bad.returncode != 0 and "расходятся" in rc_bad.stderr, (q, n2, o and o["switch"], rc.stderr[-300:], rc_bad.stderr[-200:]))

# H6. Цепочка в песочнице (параметры дня 3): задание пересчёта без сводки; страница
SB = os.path.join(tmp, "sb")
for rel in ("docs/school/jobs/make_day.py", "kid/subjects.py", "docs/school/phone_brain.txt", "apps/phone/index.html", "gha_par/school_d02.sh",
            "gha_out/school_d02/state/meta.json", "gha_out/school_d02/summary.json"):
    os.makedirs(os.path.dirname(os.path.join(SB, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(SB, rel))
# REF — мозг на телефоне из phone_brain.txt (дни 2–3 шли с kid6_grow; с 16.12 на телефоне конец дня 4): цепочка сверяет его, а не номер дня
L = [x.strip() for x in open(os.path.join(SB, "docs/school/phone_brain.txt"), encoding="utf-8") if x.strip() and not x.startswith("#")]
P3 = ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", L[0], "1", "29:30", "155"]
chain = lambda P: subprocess.run([sys.executable, "docs/school/jobs/make_day.py", "--chain"] + P, cwd=SB, env=ENV, capture_output=True, text=True, timeout=120).returncode
res = {"real": chain(P3)}
open(os.path.join(SB, "gha_par/school_d02_v2.sh"), "w").write("# пересчёт\n"); res["v2job_no_sum"] = chain(P3)
os.makedirs(os.path.join(SB, "gha_out/school_d02_v2")); shutil.copy(os.path.join(ROOT, "gha_out/school_d02/summary.json"), os.path.join(SB, "gha_out/school_d02_v2/summary.json"))
res["v2_old_prevsum"] = chain(P3); res["v2_new_prevsum"] = chain(P3[:2] + ["gha_out/school_d02_v2/summary.json"] + P3[3:])
os.remove(os.path.join(SB, "gha_par/school_d02_v2.sh")); shutil.rmtree(os.path.join(SB, "gha_out/school_d02_v2"))
page = open(os.path.join(ROOT, "apps/phone/index.html"), encoding="utf-8").read()
src = re.findall(r"^const SRC='([^'\n]*)';", page, re.M); other = src[0].replace(L[1], "gha_out/kid5_export/brain.json") if len(src) == 1 else None
for nm, txt in (("comment_only", page.replace(f"const SRC='{src[0]}';", f"const SRC='{other}'; // прежний: '{src[0]}'")),
                ("two_src", page.replace(f"const SRC='{src[0]}';", f"const SRC='{src[0]}';\nconst SRC='{other}';")),
                ("other_src", page.replace(f"const SRC='{src[0]}';", f"const SRC='{other}';")),
                ("comment_right", page.replace(f"const SRC='{src[0]}';", f"const SRC = '{other}';\n// const SRC='{src[0]}';")),  # мутант C03
                ("suffix", page.replace(f"const SRC='{src[0]}';", f"const SRC='{src[0]}.old';")),  # мутант C05
                ("fork", page.replace(f"const SRC='{src[0]}';", f"const SRC='https://raw.githubusercontent.com/other/Neu/main/{L[1]}';")),  # арбитр 5, S4
                ("branch", page.replace(f"const SRC='{src[0]}';", f"const SRC='{'/'.join(L[2].rstrip('/').split('/')[:5])}/main/{L[1]}';") if len(L) >= 3 else page),
                ("middle", page.replace(f"const SRC='{src[0]}';", f"const SRC='{L[2].rstrip('/')}/old/{L[1]}';") if len(L) >= 3 else page),
                ("prefix", page.replace(f"const SRC='{src[0]}';", f"const SRC='x{src[0]}';"))):
    open(os.path.join(SB, "apps/phone/index.html"), "w", encoding="utf-8").write(txt); res[nm] = chain(P3)
open(os.path.join(SB, "apps/phone/index.html"), "w", encoding="utf-8").write(page); res["restored"] = chain(P3)
check("H6. цепочка: день 3 — 0; есть задание пересчёта дня 2, а сводки нет — 1; сводка пересчёта есть — PREVSUM старой сводки 1, пересчёта 0;"
      " страница: путь выгрузки только в комментарии — 1, две строки SRC — 1, SRC на другой мозг — 1; верный путь — только в закомментированной"
      " строке const SRC='…', а действующая записана иначе — 1; путь с хвостом (.old) — 1; тот же путь в чужом форке — 1, в ветке main того же"
      " репозитория — 1; лишний сегмент между адресом и путём — 1; мусор перед адресом — 1; страница как была — 0;"
      " phone_brain.txt — три строки, SRC страницы = строка 3 + строка 2",
      len(src) == 1 and len(L) >= 3 and src[0] == L[2].rstrip("/") + "/" + L[1]
      and res == {"real": 0, "v2job_no_sum": 1, "v2_old_prevsum": 1, "v2_new_prevsum": 0, "comment_only": 1, "two_src": 1, "other_src": 1,
                  "comment_right": 1, "suffix": 1, "fork": 1, "branch": 1, "middle": 1, "prefix": 1, "restored": 0}, res)

# H7. Шаблон дня (текст как правило записи; поведение — E8 kid/test_school_r3.py и kid/test_school_retry_r3.py)
tpl = open(os.path.join(ROOT, "docs/school/jobs/school_day.sh"), encoding="utf-8").read(); T = [x for x in tpl.split("\n") if not x.startswith("#")]
i_rm = [i for i, x in enumerate(T) if x.startswith('rm -rf "$ST" "$OUT/log.jsonl" "$OUT/log.jsonl.gz";')]
i_cp = [i for i, x in enumerate(T) if 'cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"' in x]
i_n = [i for i, x in enumerate(T) if x.startswith('n=$(wc -l < "$OUT/log.jsonl")')]
i_sr = [i for i, x in enumerate(T) if x.startswith("python3 kid/school_read.py ")]
loop = " ".join(x for x in T if x.startswith("for t in ") or x.strip().startswith('"kid/test_school_r3.py'))
check("H7. шаблон: rm следов прошлого прогона до копии состояния (в той же строке); сводка с --days \"$n\" после подсчёта дней;"
      " в цикле самопроверок — kid/test_school_r3.py --all, kid/test_school_retry_r3.py, kid/test_school_r3fix.py --all",
      len(i_rm) == 1 and len(i_cp) == 1 and i_rm == i_cp and T[i_rm[0]].index("rm -rf") < T[i_rm[0]].index("cp ")
      and len(i_n) == 1 and len(i_sr) == 1 and i_n[0] < i_sr[0] and ' --days "$n" ' in T[i_sr[0]]
      and all(t in loop for t in ('"kid/test_school_r3.py --all"', '"kid/test_school_retry_r3.py"', '"kid/test_school_r3fix.py --all"')),
      (i_rm, i_cp, i_n, i_sr, loop[:300]))

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
