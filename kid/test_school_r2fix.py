"""Самопроверка правок автора по раунду SCHOOL р2 (находки 1, 6, 7, 9, 10, 11; reviewer/rounds/2026-12-16_SCHOOL_2/findings.md).
Запуск из корня: python3 kid/test_school_r2fix.py [--all]   (без --all — до первого провала)
Литералы — из README §8.1–8.2 (пол Г4п 0,02; освоение 0,2), из находок р2 (уровень ухода — среднее «точность 4–7 минус угадывание по
длинам» конца последнего дня предмета; свежее зерно 16122027; день жизни 5682 — первый на ступени 34, sd 1101 к концу дня 2) и из
meta.json kid6 (ступень 28, sd 795), а не из проверяемого кода.
 F1. Г4п с уровнем ухода (№ 1): пол = max(опора, уровень ухода) − 0,02; ровно на полу — пройден, на 0,0001 ниже — нет; без уровня — как раньше.
 F2. Проводка уровня ухода через --prev (№ 1): вчера смена — уровень предмета на конец вчера; без смены — переносится; поле пола в воротах.
 F3. Освоение с подтверждением на свежих наборах (№ 9): нужны оба минимума ≥ 0,2; свежие наборы чужих кодов не считаются.
 F4. Настоящая мера на мозге конца дня 2 (№ 9, № 11): свежие наборы — задачи 29–34, зерно 16122027, то же устройство, что sets();
     задача 29 — пересчётом по описанию; sd 1101.
 F5. Дни на последней ступени всего (№ 11): с дня 5682, 1101 день; не на последней ступени и без sd — нет поля; сегодняшние — как были.
 F6. Награда учителя (№ 10): жизнь с kid6 при NOAH_SUBJ=1 (KID_DAY 64) — открытие 28 → 29 при sd 796 без награды (n, r не тронуты,
     no_reward в hist); следующее открытие по сроку (15 дней) — награда 1/15 рычагу, без no_reward.
 F7. make_day.py --chain (№ 6): параметры дня 3 — сходится; каждый неверный параметр — код 1; в песочнице — смена предмета, рост, страница.
 F8. Длина дня (№ 7): в шаблоне — noah.py 450 и запись причины остановки; строка days.txt на 450 и 300 строках журнала.
 F9. Тень весов в мере (апгрейд № 50 поиска 16.12, описательно): kid_ema на мозге конца дня 2 — пересчётом."""
import json, os, re, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state"); D2 = os.path.join(ROOT, "gha_out", "school_d02", "state")
tmp = tempfile.mkdtemp(prefix="school_r2fix_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


STUB = r"""
import copy, json, os, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F
def per(s1, s2=.5):
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for _ in range(F)]
    for f in SR.SUBJ_CODES.get(1, []): p[f]["acc47"] = .1 + s1      # предмет 1: «точность 4–7 минус угадывание по длинам» = s1 у каждой задачи
    for f in SR.SUBJ_CODES.get(2, []): p[f]["acc47"] = .1 + s2
    return p
def meas(s1, s2=.5, stage=None, day=1, sd=None):
    st = F - 1 if stage is None else stage; p = per(s1, s2); g = SR.groups(p, st)
    return {"day": day, "stage": st, "H": 210, "subj": 2, "grows": {}, "sd": sd, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
g4p = lambda o: [v for k, v in o["checks"].items() if k.startswith("Г4п")][0]
"""

# F1. Г4п с уровнем ухода (NOAH_SUBJ=2: предмет 1 — прежний, предмет 2 — текущий)
q, r = sub(STUB + r"""
ref = meas(-.184); res = {}
res["kid6_like"] = [g4p(SR.gate_phone(ref, meas(.3))), g4p(SR.gate_phone(ref, meas(.3), {"1": .57}))]
res["edge"] = [g4p(SR.gate_phone(ref, meas(.55), {"1": .57})), g4p(SR.gate_phone(ref, meas(.5499), {"1": .57}))]
res["ref_higher"] = [g4p(SR.gate_phone(meas(.6), meas(.58), {"1": .3})), g4p(SR.gate_phone(meas(.6), meas(.5799), {"1": .3}))]
res["floor"] = SR.gate_phone(ref, meas(.3), {"1": .57})["prev_subj_floor"]
res["floor_none"] = SR.gate_phone(ref, meas(.3))["prev_subj_floor"]
print(json.dumps(res))
""", {"NOAH_SUBJ": "2"})
check("F1. Г4п: пол = max(опора, уровень ухода) − 0,02 — опора −0,184 и конец 0,3: без уровня ухода пройден, с уровнем 0,57 — нет; "
      "ровно 0,55 — пройден, 0,5499 — нет; опора 0,6 выше ухода 0,3 — пол 0,58; поле пола",
      q is not None and q["kid6_like"] == [True, False] and q["edge"] == [True, False] and q["ref_higher"] == [True, False]
      and abs(q["floor"]["1"] - .55) < 1e-12 and abs(q["floor_none"]["1"] - (-.204)) < 1e-12, q or r.stderr[-400:])

# F2. Проводка через --prev (заглушки мер, как S6 проверяющего)
q, r = sub(STUB + r"""
MS = {"A": meas(.4, .3, day=10), "R": meas(-.184, .0, stage=28, day=1), "B": meas(.2, .35, day=20)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_f2.jsonl")
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d)) for d in range(11, 21)) + "\n")
yest_end = {"kid": {"groups": {"subj1": {"over_len": .57}}}}
o1 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 1, "switch": True, "stall_today": True}, "end": yest_end})
o2 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 2, "switch": False}, "end": yest_end, "subjects_left": {"1": .57}})
o3 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 1, "switch": False}, "end": yest_end})
o4 = SR.summary("A", "B", lg, ref="R", prev=None)
o5 = SR.summary("A", "B", lg, ref="R", prev={"switch": {"subject": 1, "switch": False, "stall_today": True}, "end": yest_end})
print(json.dumps({"left": [o1["subjects_left"], o2["subjects_left"], o3["subjects_left"], o4["subjects_left"], o5["subjects_left"]],
                  "g4p": [g4p(o["gate_phone"]) for o in (o1, o2, o3, o4, o5)], "floor1": o1["gate_phone"]["prev_subj_floor"]}))
""", {"NOAH_SUBJ": "2"}, tmp)
check("F2. --prev: вчера смена предмета 1 — уровень ухода 0,57 (конец вчера), Г4п против пола 0,55 — нет (конец 0,2); без смены — переносится "
      "из subjects_left; без смены и без поля — пусто, Г4п против опоры — да; без --prev — пусто; первый день застоя без смены — пусто",
      q is not None and q["left"] == [{"1": .57}, {"1": .57}, {}, {}, {}] and q["g4p"] == [False, False, True, True, True]
      and abs(q["floor1"]["1"] - .55) < 1e-12, q or r.stderr[-400:])

# F3. Освоение: подтверждение на свежих наборах (NOAH_SUBJ=1)
q, r = sub(r"""
import json, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F; C = SR.SUBJ_CODES[1]
def meas(ov, fresh=None, codes=None):
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .1, "acc10": .9, "guess10": .3} for _ in range(F)]
    for f in C: p[f]["acc47"] = .1 + ov
    m = {"kid": {"per": p, "groups": SR.groups(p, F - 1)}}
    if fresh is not None: m["kid_fresh"] = {"codes": codes or C, "over_len": [.5] * (len(C) - 1) + [fresh]}
    return m
a = meas(.1)
print(json.dumps([SR.switch(a, meas(.3))["mastery"], SR.switch(a, meas(.3, .15))["mastery"], SR.switch(a, meas(.3, .2))["mastery"],
                  SR.switch(a, meas(.3, .1999))["mastery"], SR.switch(a, meas(.15, .5))["mastery"], SR.switch(a, meas(.3, .15, codes=[0] * len(C)))["mastery"],
                  SR.switch(a, meas(.3, .15))["fresh_min_over_len"]]))
""", {"NOAH_SUBJ": "1"})
check("F3. освоение: без свежей меры — по основной (0,3 — да); свежий минимум 0,15 — нет; ровно 0,2 — да; 0,1999 — нет; основная 0,15 и свежая 0,5 — нет; "
      "свежая мера чужих кодов не считается; поле свежего минимума",
      q is not None and q[:6] == [True, False, True, False, False, True] and abs(q[6] - .15) < 1e-12, q or r.stderr[-400:])

# F4. Настоящая мера на мозге конца дня 2: свежие наборы (зерно 16122027) и sd
q, r = sub(r"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
K = SR.K; m = SR.measure(sys.argv[2], SR.sets())
nets, meta = K.load(sys.argv[2]); n = nets["kid"]
rg = np.random.default_rng(16122027); f = 29
for d in range(1, 8): K.batch(rg, [f] * 100, nd=d)               # описание: длины 1–7 по 100, 4–7 по 200, 10 цифр 300 — первой идёт задача 29
s47 = [K.batch(rg, [f] * 200, nd=d) for d in range(4, 8)]
acc = sum(int((n.fwd(X)[1].argmax(1) == Y).sum()) for X, Y in s47) / 800
gl = float(np.mean([np.bincount(Y, minlength=10).max() / 200 for _, Y in s47]))
main29 = m["kid"]["per"][29]["acc47"] - m["kid"]["per"][29]["guess47_len"]
print(json.dumps({"codes": m["kid_fresh"]["codes"], "f29": m["kid_fresh"]["over_len"][0], "mine29": acc - gl, "main29": main29, "sd": m["sd"],
                  "n": len(m["kid_fresh"]["over_len"])}))
""", {"NOAH_SUBJ": "1"}, D2)
check("F4. мера на мозге конца дня 2: свежие наборы — задачи 29–34; задача 29 — пересчётом по описанию (зерно 16122027); не та же, что на основных; sd 1101",
      q is not None and q["codes"] == list(range(29, 35)) and q["n"] == 6 and abs(q["f29"] - q["mine29"]) < 1e-12 and q["f29"] != q["main29"] and q["sd"] == 1101,
      q or r.stderr[-400:])

q, r = sub(r"""
import json, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
codes, FS = SR.fresh_sets()
print(json.dumps({"codes": codes, "n": len(FS), "shape": [len(FS[0][0]), len(FS[0][1]), len(FS[0][2][1])], "y17": [len(y) for _, y in FS[0][0]], "y47": [len(y) for _, y in FS[0][1]]}))
""", {"NOAH_SUBJ": "2"})
check("F4б. свежие наборы при двух предметах — задачи текущего предмета 35–40: на задачу 7 длин 1–7 по 100, 4 длины 4–7 по 200, 10 цифр 300",
      q == {"codes": list(range(35, 41)), "n": 6, "shape": [7, 4, 300], "y17": [100] * 7, "y47": [200] * 4}, q or r.stderr[-400:])

# F9. Тень весов в мере (апгрейд № 50, описательно): на мозге конца дня 2 — пересчётом задачи 0 и 32 по kid2 (как проверка тени в жизни)
q, r = sub(r"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
K = SR.K; S = SR.sets(); m = SR.measure(sys.argv[2], S)
nets, meta = K.load(sys.argv[2]); sh = K.orient(K._net()(np.random.default_rng(0))); sh.p = nets["kid"].ema
acc = lambda f: float((sh.fwd(S[f][2][0])[1].argmax(1) == S[f][2][1]).mean())
print(json.dumps({"has": "kid_ema" in m, "n": len(m["kid_ema"]["per"]), "a0": [m["kid_ema"]["per"][0]["acc10"], acc(0)], "a32": [m["kid_ema"]["per"][32]["acc10"], acc(32)],
                  "differs": any(m["kid_ema"]["per"][f] != m["kid"]["per"][f] for f in range(len(m["kid"]["per"]))), "grp": sorted(m["kid_ema"]["groups"])}))
""", {"NOAH_SUBJ": "1"}, D2)
check("F9. тень весов: в мере есть kid_ema по всем 35 задачам; задачи 0 и 32 (10 цифр) — пересчётом тенью; тень не равна сырым весам",
      q is not None and q["has"] and q["n"] == 35 and q["a0"][0] == q["a0"][1] and q["a32"][0] == q["a32"][1] and q["differs"] and "subj1" in q["grp"], q or r.stderr[-400:])

# F5. Дни на последней ступени всего (заглушки мер)
q, r = sub(STUB + r"""
MS = {"A": meas(.4, day=6289, sd=608), "B": meas(.5, day=6782, sd=1101), "B28": meas(.5, stage=F - 2, day=6782, sd=3), "B0": meas(.5, day=6782)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_f5.jsonl")
rec = lambda d, st: {"day": d, "stage": st, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                     "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d, F - 1)) for d in range(6290, 6783)) + "\n")
o = SR.summary("A", "B", lg); o28 = SR.summary("A", "B28", lg); o0 = SR.summary("A", "B0", lg)
print(json.dumps({"total": o["last_stage_total"], "today": o["last_stage"], "t28": o28["last_stage_total"], "t0": o0["last_stage_total"]}))
""", {"NOAH_SUBJ": "1"}, tmp)
check("F5. последняя ступень: всего — с дня 5682 (урок открыт в конце дня 5681; SCHOOL р3 № 12), 1101 день (конец дня 2); сегодня — 6290, 493; не на последней ступени и без sd — поля нет",
      q == {"total": {"first_day": 5682, "unlock_day": 5681, "days": 1101}, "today": {"first_day": 6290, "days": 493}, "t28": None, "t0": None}, q or r.stderr[-400:])

# F6. Награда учителя: жизнь с kid6 (ступень 28, sd 795) при NOAH_SUBJ=1
st = os.path.join(tmp, "life"); os.makedirs(st)
for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(KID6, fn), st)
m0 = json.load(open(os.path.join(st, "meta.json")))
rl = subprocess.run([sys.executable, "noah.py", "16", st + "_out", st], cwd=HERE, env=dict(ENV, KID_DAY="64", NOAH_SUBJ="1"), capture_output=True, text=True, timeout=1800)
m1 = json.load(open(os.path.join(st, "meta.json"))) if rl.returncode == 0 else None
if m1:
    T0, T1 = m0["teacher"], m1["teacher"]; h = T1["hist"][len(T0["hist"]):]
    i = [x["arm"] for x in h][1] if len(h) > 1 else None; j = T1["arms"].index(i) if i is not None else None
    dn = [a - b for a, b in zip(T1["n"], T0["n"])]; dr = [a - b for a, b in zip(T1["r"], T0["r"])]
    want_n = [int(k == j) for k in range(len(dn))]
check("F6. учитель: открытие 28 → 29 при sd 796 — без награды (no_reward в hist); следующее — по сроку, 15 дней, награда 1/15 рычагу этой ступени",
      m1 is not None and m0["stage"] == 28 and m0["sd"] == 795 and len(h) == 2 and h[0] == {"stage": 28, "arm": h[0]["arm"], "days": 796, "no_reward": True}
      and h[1] == {"stage": 29, "arm": i, "days": 15} and dn == want_n and all(abs(x - (1 / 15 if k == j else 0)) < 1e-12 for k, x in enumerate(dr))
      and m1["stage"] == 30, (rl.stderr[-300:], h if m1 else None, dn if m1 else None))

# F7. make_day.py --chain на настоящих днях (только чтение)
GEN = [sys.executable, os.path.join("docs", "school", "jobs", "make_day.py"), "--chain"]
# REF — мозг на телефоне из phone_brain.txt (дни 2–3 шли с kid6_grow; 16.12 телефон сменён на конец дня 4, README школы §8.1)
PB = [x.strip() for x in open(os.path.join(ROOT, "docs", "school", "phone_brain.txt"), encoding="utf-8") if x.strip() and not x.startswith("#")]
D3 = ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", PB[0], "1", "29:30", "155"]
D2c = ["2", "gha_out/school_d01/state", "gha_out/school_d01_v2/summary.json", PB[0], "1", "29:30", "155"]
bad = {1: "gha_out/school_d01/state", 2: "gha_out/school_d01_v2/summary.json", 3: "gha_out/school_d02/state", 4: "2", 5: "29:30,35:30", 6: "160"}
run = lambda a: subprocess.run(GEN + a, cwd=ROOT, env=ENV, capture_output=True, text=True, timeout=120).returncode
rc_good = [run(D3), run(D2c)]; rc_bad = {k: run(D3[:k] + [v] + D3[k + 1:]) for k, v in bad.items()}
rc_d2 = run(D2c[:2] + ["gha_out/school_d01/summary.json"] + D2c[3:])
check("F7. --chain: дни 3 и 2 — код 0; неверные PREV, PREVSUM, REF, SUBJ, GROWS, MIN — код 1; день 2 со сводкой первой редакции вместо _v2 — код 1",
      rc_good == [0, 0] and all(v == 1 for v in rc_bad.values()) and rc_d2 == 1, (rc_good, rc_bad, rc_d2))

# F7б. песочница: вчера смена (предмет 2 и рост 35:30 — сходится; предмет 1 — нет); вчера уже предмет 2 — новый рост нельзя; страница не та — нет
sb = os.path.join(tmp, "sb")
for rel in ("docs/school/jobs/make_day.py", "docs/school/phone_brain.txt", "kid/subjects.py", "apps/phone/index.html", "gha_par/school_d02.sh",
            "gha_out/school_d02/state/meta.json", "gha_out/school_d02/summary.json"):
    os.makedirs(os.path.dirname(os.path.join(sb, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(sb, rel))
sp = os.path.join(sb, "gha_out/school_d02/summary.json"); jp = os.path.join(sb, "gha_par/school_d02.sh"); pp = os.path.join(sb, "docs/school/phone_brain.txt")
mp = os.path.join(sb, "gha_out/school_d02/state/meta.json")
S0, J0, P0, M0 = open(sp).read(), open(jp).read(), open(pp).read(), open(mp).read()
PL = [x.strip() for x in P0.splitlines() if x.strip() and not x.startswith("#")]; assert P0.count(PL[1]) == 1  # строка выгрузки — одна
def sb_run(a, sw=None, subj=None, page=None, end=None):
    sm = json.loads(S0)
    if sw: sm["switch"].update(sw)
    if end: sm["end"].update(end)
    open(sp, "w").write(json.dumps(sm)); open(jp, "w").write(J0.replace("export NOAH_SUBJ=1 ", f"export NOAH_SUBJ={subj} ") if subj else J0)
    open(pp, "w").write(P0.replace(PL[1], "gha_out/" + page) if page else P0)
    return subprocess.run([sys.executable, "docs/school/jobs/make_day.py", "--chain"] + a, cwd=sb, env=ENV, capture_output=True, text=True, timeout=120).returncode
A = lambda subj, gr: ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", PL[0], subj, gr, "155"]
rb = [sb_run(A("2", "29:30,35:30"), {"switch": True}), sb_run(A("1", "29:30"), {"switch": True}), sb_run(A("2", "29:30"), {"switch": True}),
      sb_run(A("2", "29:30,35:30"), {"subject": 2, "switch": False}, subj=2), sb_run(A("2", "29:30"), {"subject": 2, "switch": False}, subj=2),
      sb_run(A("1", "29:30")), sb_run(A("1", "29:30"), page="kid5_export/brain.json"), sb_run(A("2", "29:30,36:30"), {"switch": True}),
      sb_run(A("1", "29:30"), end={"day": 6781}), sb_run(A("1", "29:30"), end={"stage": 33})]
check("F7б. --chain в песочнице: вчера смена — предмет 2 с ростом 35:30 и без него — да, предмет 1 — нет; вчера уже предмет 2 — новый рост 35:30 — нет, "
      "без него — да; без правок — да; страница читает другой мозг — нет; рост не на входе в предмет (36) — нет; сводка другого дня или урока — нет",
      rb == [0, 1, 0, 1, 0, 0, 1, 1, 1, 1], rb)

# F8. Длина дня: 450 дней жизни, причина остановки
tpl = open(os.path.join(ROOT, "docs", "school", "jobs", "school_day.sh"), encoding="utf-8").read()
line = [x for x in tpl.split("\n") if "days.txt" in x and x.startswith("n=")]
outs = []
for nlines in (450, 300):
    od = os.path.join(tmp, f"o{nlines}"); os.makedirs(od)
    open(os.path.join(od, "log.jsonl"), "w").write("{}\n" * nlines)
    rr = subprocess.run(["bash", "-c", "set -euo pipefail; OUT=" + od + "; " + line[0].replace("__MIN__", "155")], capture_output=True, text=True) if line else None
    outs.append(open(os.path.join(od, "days.txt")).read().strip() if rr and rr.returncode == 0 else None)
check("F8. шаблон: noah.py 450 дней; days.txt — «450 из 450: полный учебный день» и «300 из 450: стоп по часам»",
      re.search(r'python3 noah\.py 450 "\.\./\$OUT" "\.\./\$ST" \$\(\(__MIN__\*60\)\)', tpl) is not None and "noah.py 4000" not in tpl
      and outs == ["дней жизни 450 из 450: полный учебный день", "дней жизни 300 из 450: стоп по часам (предохранитель 155 минут)"], outs)
ch = [x for x in tpl.split("\n") if "make_day.py --chain" in x and not x.startswith("#")]
dv = re.search(r'--chain "\$\((.*)\)" "\$PREV"', ch[0]) if len(ch) == 1 else None   # вывод номера дня — из строки шаблона, а не свой
nn = [subprocess.run(["bash", "-c", "OUT=" + o + "; " + dv.group(1)], capture_output=True, text=True).stdout.strip() for o in ("gha_out/school_d04", "gha_out/school_d10")] if dv else None
loop = [x for x in tpl.split("\n") if x.startswith("for t in ")]
check("F8б. шаблон: --chain с параметрами дня до жизни, его вывод — chain.txt; номер дня из папки (04 → 4, 10 → 10); в задании — граница float, генератор и эта самопроверка",
      len(ch) == 1 and '"$PREV" "$PREVSUM" "$REF" __SUBJ__ __GROWS__ __MIN__ | tee "$OUT/chain.txt"' in ch[0] and tpl.index(ch[0]) < tpl.index("export NOAH_SUBJ=")
      and nn == ["4", "10"] and len(loop) == 1 and all(t in loop[0] for t in ("kid/test_school_boundary_r2.py", "docs/school/jobs/test_make_day.py --all", "kid/test_school_r2fix.py --all")),
      (ch, nn, loop))

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
