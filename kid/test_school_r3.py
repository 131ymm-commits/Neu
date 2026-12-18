"""Дополнение к самопроверке школы (Независимый проверяющий, SCHOOL р3, патч): правки автора по р2 — допуск EPS на всех сравнениях,
свежие наборы, тень весов, Г4п, награда учителя на границе срока, цепочка дней, проводка шаблона дня. Ставится рядом: kid/test_school_r3.py;
запуск из корня: python3 kid/test_school_r3.py [--all]   (без --all — до первого провала)
Литералы — из README §8.1, §8.2, §8.10 (пороги 0,02 / 0,1 / 0,2 / 0,05; «≥ / ≤ / не больше»; зерно 16122027; 450 дней; MIN 60–155),
из находок р3 (точные пары счётов найдены перебором, boundary_r3.py) и из шаблона school_day.sh как правила, а не из проверяемого кода.
 E1. Точные границы во float для сравнений, которых нет в test_school_boundary_r2.py: Г1 и Г2 по среднему, Г2 у задачи, Г4 по среднему,
     Г4п, освоение на свежих наборах. Каждый случай ровно на пороге в долях кода (k/300, k/800, m/200) — по README «проходит».
 E2. Свежие наборы — все задачи текущего предмета: независимый пересчёт «точность 4–7 минус угадывание по длинам» на мозге конца дня 2
     (зерно 16122027; на задачу 7×100 длин 1–7, 4×200 длин 4–7, 300 на 10 цифрах; задачи подряд).
 E3. Тень весов: группы kid_ema — из её же задач (прежние 24 на 10 цифрах, матрицы 4–7, предмет).
 E4. Г4п — только прежние предметы: пол без текущего предмета; падение текущего предмета против опоры Г4п не решает.
 E5. last_stage_total при sd = 0 на последней ступени — нет поля (дней на ней ещё нет).
 E6. Учитель на границе срока при входе в предмет: sd 14 → 15 — награда 1/15; sd 15 → 16 — без награды (no_reward), «дольше срока».
 E7. --chain в песочнице: копия вчерашнего состояния или сводки по другому пути — нет; REF — строка выгрузки — нет; страница с путём
     только в комментарии — нет; в день смены вчерашний рост выпал — нет; MIN 59 и 156 — нет, 60 и 155 — да.
 E8. Шаблон дня на стенде с заглушками команд: порядок (цепочка, шесть самопроверок, жизнь, сводка), аргументы цепочки, жизни
     (450 дней, бюджет MIN·60, состояние из PREV, NOAH_SUBJ/GROWS/FINAL) и сводки (--ref REF --prev PREVSUM); самопроверки — без NOAH_*;
     провал цепочки, любой самопроверки и сводки останавливает задание до жизни (или с кодом ≠ 0); days.txt на 450 / 449 / 400 строках.

Копия автора (16.12.2026) с reviewer/rounds/2026-12-16_SCHOOL_3/test_school_r3.py; правки только в E8, по правкам шаблона после р3
(README §8.11), каждая помечена «копия автора»:
 - заглушка python3 знает и новые самопроверки задания (kid/test_school_retry_r3.py, kid/test_school_r3fix.py);
 - сводка получает --days с числом дней жизни (SCHOOL р3 № 6): E8а ждёт «--days 450»;
 - E8б проверяет остановку и на трёх новых самопроверках (было шесть, стало девять).
Правки автора по SCHOOL р4 (16.12.2026), помечены «копия автора»: заглушка python3 в E8 знает kid/test_school_r4.py и kid/test_school_r4fix.py,
E8б проверяет остановку и на них (стало одиннадцать); журнал E5 — дни 6290–6782 (сводка сверяет журнал с днями мер начала и конца, р4 № 2)."""
import gzip, json, os, re, shutil, stat, subprocess, sys, tempfile
from fractions import Fraction as Fr
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state"); D2 = os.path.join(ROOT, "gha_out", "school_d02", "state")
tmp = tempfile.mkdtemp(prefix="school_r3_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


STUB = r"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F; C1, C2 = SR.SUBJ_CODES[1], SR.SUBJ_CODES[2]
def per(acc10=None, ok47=None, mlen=None):
    p = []
    for f in range(F):
        k10 = (acc10 or {}).get(f, 270); o = (ok47 or {}).get(f, 600); ms = (mlen or {}).get(f, [40, 40, 40, 40])
        p.append({"acc17": .9, "self17": 0., "self17s": 0., "acc47": o / 800, "guess47": max(ms) / 200, "guess47_len": float(np.mean([m / 200 for m in ms])),
                  "acc10": float(np.mean(np.array([1] * k10 + [0] * (300 - k10), bool))), "guess10": .3})
    return p
def meas(stage=None, sd=None, day=1, **kw):
    p = per(**kw); st = F - 1 if stage is None else stage; g = SR.groups(p, st)
    return {"day": day, "stage": st, "H": 210, "sd": sd, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
def chk(g, pre): return [v for k, v in g["checks"].items() if k.startswith(pre)][0]
"""

# E1. точные границы (NOAH_SUBJ=2: предмет 1 — прежний, предмет 2 — текущий); пары — из перебора boundary_r3.py
KR3 = [253, 266, 242, 203, 244, 250, 296, 242, 276, 266, 272, 266, 249, 286, 251, 254, 280, 281, 215, 278, 254, 252, 226, 257]
KB3 = [253, 258, 238, 203, 233, 250, 296, 218, 276, 246, 264, 246, 249, 286, 236, 254, 276, 281, 215, 278, 243, 245, 214, 257]
OR5, OB5 = [642, 631, 328, 383, 551], [627, 622, 328, 345, 533]
OK8 = [354, 331, 321, 253, 277, 455]; ML8 = [[30, 55, 53, 47], [50, 28, 37, 30], [25, 29, 53, 59], [53, 30, 27, 57], [57, 49, 56, 59], [44, 33, 41, 29]]
OR10, OB10 = [551, 594, 429, 341, 482, 698], [550, 589, 418, 336, 477, 629]
ML10 = [[45, 27, 41, 29], [54, 55, 46, 39], [47, 27, 28, 44], [46, 33, 46, 42], [34, 43, 49, 31], [46, 41, 50, 39]]
exact = [Fr(sum(KR3) - sum(KB3), 7200) == Fr(1, 50) and max(a - b for a, b in zip(KR3, KB3)) <= 25,
         Fr(sum(OR5) - sum(OB5), 4000) == Fr(1, 50) and max(a - b for a, b in zip(OR5, OB5)) < 80,
         sum(Fr(o, 800) - Fr(sum(m), 800) for o, m in zip(OK8, ML8)) / 6 == Fr(1, 5) and min(Fr(o - sum(m), 800) for o, m in zip(OK8, ML8)) > Fr(1, 20),
         Fr(sum(OR10) - sum(OB10), 4800) == Fr(1, 50)]
q, r = sub(STUB + r"""
L = json.loads(sys.argv[2]); res = {}
r_, b_ = meas(acc10=dict(enumerate(L["KR3"]))), meas(acc10=dict(enumerate(L["KB3"]))); res["Г1 среднее"] = chk(SR.gate_phone(r_, b_), "Г1 ")
r_, b_ = meas(ok47=dict(zip(range(24, 29), L["OR5"]))), meas(ok47=dict(zip(range(24, 29), L["OB5"]))); res["Г2 среднее"] = chk(SR.gate_phone(r_, b_), "Г2 ")
r_, b_ = meas(ok47={26: 137}), meas(ok47={26: 57, 27: 640}); res["Г2 задача 137/800 → 57/800 (среднее −0,01)"] = chk(SR.gate_phone(r_, b_), "Г2 ")
b_ = meas(ok47=dict(zip(C2, L["OK8"])), mlen=dict(zip(C2, L["ML8"]))); res["Г4 среднее"] = chk(SR.gate_phone(meas(), b_), "Г4 ")
ml = dict(zip(C1, L["ML10"])); r_, b_ = meas(ok47=dict(zip(C1, L["OR10"])), mlen=ml), meas(ok47=dict(zip(C1, L["OB10"])), mlen=ml)
res["Г4п против опоры"] = chk(SR.gate_phone(r_, b_), "Г4п")
lv = r_["kid"]["groups"]["subj1"]["over_len"]; low = meas(ok47=dict(zip(C1, [400] * 6)), mlen=ml)
res["Г4п против уровня ухода (json)"] = chk(SR.gate_phone(low, b_, json.loads(json.dumps({"1": lv}))), "Г4п")
a_ = meas(); b_ = meas(ok47={f: 700 for f in C2}); b_["kid_fresh"] = {"codes": C2, "over_len": [.5] * 5 + [376 / 800 - float(np.mean([54 / 200] * 4))]}
res["освоение на свежих 376/800 − 4·54/800"] = SR.switch(a_, b_)["mastery"]
print(json.dumps(res, ensure_ascii=False))
""", {"NOAH_SUBJ": "2"}, json.dumps({"KR3": KR3, "KB3": KB3, "OR5": OR5, "OB5": OB5, "OK8": OK8, "ML8": ML8, "OR10": OR10, "OB10": OB10, "ML10": ML10}))
check("E1. точные границы во float: Г1 и Г2 по среднему (ровно 0,02), Г2 у задачи (ровно 0,1), Г4 по среднему (ровно 0,2), Г4п (ровно 0,02 — "
      "от опоры и от уровня ухода из json), освоение на свежих (ровно 0,2) — по README проходят",
      all(exact) and q is not None and all(v is True for v in q.values()) and len(q) == 7, (exact, q or r.stderr[-400:]))

# E2–E3. свежие наборы всех задач предмета и группы тени — на мозге конца дня 2 (NOAH_SUBJ=1)
q, r = sub(r"""
import json, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
K = SR.K; m = SR.measure(sys.argv[2], SR.sets()); nets, _ = K.load(sys.argv[2]); n = nets["kid"]
rg = np.random.default_rng(16122027); mine = []
for f in range(29, 35):   # описание README §8.10 / sets(): на задачу 7×100 (1–7), 4×200 (4–7), 300 на 10 цифрах, задачи подряд
    for d in range(1, 8): K.batch(rg, [f] * 100, nd=d)
    s47 = [K.batch(rg, [f] * 200, nd=d) for d in range(4, 8)]; K.batch(rg, [f] * 300, nd=10)
    acc = sum(int((n.fwd(X)[1].argmax(1) == Y).sum()) for X, Y in s47) / 800
    mine.append(acc - float(np.mean([np.bincount(Y, minlength=10).max() / 200 for _, Y in s47])))
e = m["kid_ema"]; eg = e["groups"]
grp = {"old10": [eg["old"]["acc10"], float(np.mean([e["per"][f]["acc10"] for f in range(24)]))],
       "mm47": [eg["mm"]["acc47"], float(np.mean([e["per"][f]["acc47"] for f in range(24, 29)]))],
       "subj1": [eg["subj1"]["over_len"], float(np.mean([e["per"][f]["acc47"] - e["per"][f]["guess47_len"] for f in range(29, 35)]))],
       "raw_old10": m["kid"]["groups"]["old"]["acc10"]}
print(json.dumps({"fresh": m["kid_fresh"]["over_len"], "mine": mine, "grp": grp}))
""", {"NOAH_SUBJ": "1"}, D2)
check("E2. свежие наборы: все 6 задач предмета 1 на мозге конца дня 2 — независимый пересчёт по описанию (зерно 16122027)",
      q is not None and len(q["fresh"]) == 6 and all(abs(a - b) < 1e-12 for a, b in zip(q["fresh"], q["mine"])), q or r.stderr[-400:])
check("E3. тень весов: группы kid_ema — из её же задач (прежние 24 на 10 цифрах, матрицы 4–7, предмет 1); не равны сырым",
      q is not None and all(abs(v[0] - v[1]) < 1e-12 for k, v in q["grp"].items() if k != "raw_old10") and q["grp"]["old10"][0] != q["grp"]["raw_old10"],
      q and q["grp"] or r.stderr[-400:])

# E4–E5. Г4п только по прежним предметам; last_stage_total при sd = 0
q, r = sub(STUB + r"""
ref = meas(ok47={f: 700 for f in C2}); end = meas(ok47={f: 400 for f in C2})   # текущий предмет 2 упал на 0,375 против опоры, предмет 1 — как был
g = SR.gate_phone(ref, end)
import copy, os
MS = {"A": meas(day=6289, sd=608), "B": meas(day=6782, sd=0)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_e5.jsonl")
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("".join(json.dumps(rec(d)) + "\n" for d in range(6290, 6783)))  # копия автора (SCHOOL р4 № 2): журнал — дни 6290–6782, как дни мер; было одна строка дня 6782
print(json.dumps({"floor_keys": sorted(g["prev_subj_floor"]), "g4p": chk(g, "Г4п"), "g4": chk(g, "Г4 "), "lst0": SR.summary("A", "B", lg)["last_stage_total"]}))
""", {"NOAH_SUBJ": "2"}, tmp)
check("E4. Г4п — только прежние предметы: пол — предмет 1; падение текущего предмета 2 против опоры Г4п не решает (его решает Г4)",
      q is not None and q["floor_keys"] == ["1"] and q["g4p"] is True, q or r.stderr[-400:])
check("E5. last_stage_total: последняя ступень и sd = 0 (урок открыт в последний день) — поля нет", q is not None and q["lst0"] is None, q or r.stderr[-400:])

# E6. учитель на границе срока при входе в предмет: kid6 (ступень 28 — последняя у 29 задач), NOAH_SUBJ=1, один день, KID_DAY 64
res6 = {}
for sd0 in (14, 15):
    st = os.path.join(tmp, f"life{sd0}"); os.makedirs(st)
    for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(KID6, fn), st)
    mp = os.path.join(st, "meta.json"); m0 = json.load(open(mp)); m0["sd"] = sd0; json.dump(m0, open(mp, "w"), ensure_ascii=False, indent=1)
    rl = subprocess.run([sys.executable, "noah.py", "1", st + "_out", st], cwd=HERE, env=dict(ENV, KID_DAY="64", NOAH_SUBJ="1"), capture_output=True, text=True, timeout=1800)
    m1 = json.load(open(mp)) if rl.returncode == 0 else None
    if m1:
        T0, T1 = m0["teacher"], m1["teacher"]; h = T1["hist"][len(T0["hist"]):]; j = T0["cur"]
        res6[sd0] = {"hist": h, "dn": [a - b for a, b in zip(T1["n"], T0["n"])], "dr": [a - b for a, b in zip(T1["r"], T0["r"])], "j": j, "stage": m1["stage"]}
    else: res6[sd0] = rl.stderr[-300:]
ok15 = isinstance(res6.get(14), dict) and res6[14]["hist"] == [{"stage": 28, "arm": [.4, .6, .8][res6[14]["j"]], "days": 15}] \
    and res6[14]["dn"] == [int(k == res6[14]["j"]) for k in range(3)] and all(abs(x - (1 / 15 if k == res6[14]["j"] else 0)) < 1e-12 for k, x in enumerate(res6[14]["dr"]))
ok16 = isinstance(res6.get(15), dict) and res6[15]["hist"] == [{"stage": 28, "arm": [.4, .6, .8][res6[15]["j"]], "days": 16, "no_reward": True}] \
    and res6[15]["dn"] == [0, 0, 0] and res6[15]["dr"] == [0, 0, 0]
check("E6. учитель на входе в предмет: ступень 28 стояла 15 дней — награда 1/15 и n + 1; 16 дней — «дольше срока»: без награды, no_reward",
      ok15 and ok16 and res6[14]["stage"] == res6[15]["stage"] == 29, res6)

# E7. --chain в песочнице (параметры дня 3; только чтение репозитория)
sb = os.path.join(tmp, "sb")
for rel in ("docs/school/jobs/make_day.py", "docs/school/phone_brain.txt", "kid/subjects.py", "apps/phone/index.html", "gha_par/school_d02.sh",
            "gha_out/school_d02/state/meta.json", "gha_out/school_d02/summary.json"):
    os.makedirs(os.path.dirname(os.path.join(sb, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(sb, rel))
for rel in ("gha_out/school_d02b/state/meta.json", "gha_out/school_d02b/summary.json"):
    os.makedirs(os.path.dirname(os.path.join(sb, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel.replace("d02b", "d02")), os.path.join(sb, rel))
sp, jp, pg = (os.path.join(sb, x) for x in ("gha_out/school_d02/summary.json", "gha_par/school_d02.sh", "apps/phone/index.html"))
# копия автора (16.12.2026, телефон сменён на мозг конца дня 4): песочница E7 — с мозгом телефона дней 2–3 (kid6), литералы ниже — его
open(os.path.join(sb, "docs/school/phone_brain.txt"), "w", encoding="utf-8").write("gha_out/kid6_grow/state\ngha_out/kid6_export/brain.json\n")  # копия автора
_g = open(pg, encoding="utf-8").read(); _s = re.findall(r"^const SRC='[^'\n]*';", _g, re.M); assert len(_s) == 1  # копия автора
open(pg, "w", encoding="utf-8").write(_g.replace(_s[0], "const SRC='https://raw.githubusercontent.com/131ymm-commits/Neu/claude/practical-pasteur-86vf4h/gha_out/kid6_export/brain.json';"))  # копия автора
S0, J0, G0 = open(sp).read(), open(jp).read(), open(pg).read()
def run7(a, sw=None, job=None, page=None):
    sm = json.loads(S0)
    if sw: sm["switch"].update(sw)
    open(sp, "w").write(json.dumps(sm)); open(jp, "w").write(job or J0); open(pg, "w").write(page or G0)
    return subprocess.run([sys.executable, "docs/school/jobs/make_day.py", "--chain"] + a, cwd=sb, env=ENV, capture_output=True, text=True, timeout=120).returncode
A = lambda prev="gha_out/school_d02/state", ps="gha_out/school_d02/summary.json", ref="gha_out/kid6_grow/state", subj="1", gr="29:30", mn="155": ["3", prev, ps, ref, subj, gr, mn]
J2 = J0.replace("export NOAH_SUBJ=1 NOAH_GROWS=29:30 ", "export NOAH_SUBJ=2 NOAH_GROWS=29:30,35:30 ")
pg_c = G0.replace("kid6_export/brain.json'", "kid5_export/brain.json'") + "\n<!-- gha_out/kid6_export/brain.json -->\n"
rc7 = {"как есть": run7(A()), "PREV — копия по другому пути": run7(A(prev="gha_out/school_d02b/state")),
       "PREVSUM — копия по другому пути": run7(A(ps="gha_out/school_d02b/summary.json")), "REF — строка выгрузки": run7(A(ref="gha_out/kid6_export/brain.json")),
       "страница: путь только в комментарии": run7(A(), page=pg_c),
       "смена 2 → 3, вчерашний рост 29:30 выпал": run7(A(subj="3", gr="35:30,41:30"), sw={"subject": 2, "switch": True}, job=J2),
       "смена 2 → 3, вчерашний рост целиком": run7(A(subj="3", gr="29:30,35:30,41:30"), sw={"subject": 2, "switch": True}, job=J2),
       "MIN 59": run7(A(mn="59")), "MIN 60": run7(A(mn="60")), "MIN 156": run7(A(mn="156"))}
want7 = {"как есть": 0, "PREV — копия по другому пути": 1, "PREVSUM — копия по другому пути": 1, "REF — строка выгрузки": 1, "страница: путь только в комментарии": 1,
         "смена 2 → 3, вчерашний рост 29:30 выпал": 1, "смена 2 → 3, вчерашний рост целиком": 0, "MIN 59": 1, "MIN 60": 0, "MIN 156": 1}
check("E7. --chain: копии вчерашнего состояния и сводки по другому пути, REF — выгрузка, путь страницы только в комментарии, выпавший вчерашний рост "
      "в день смены, MIN 59 и 156 — отказ; как есть, рост целиком, MIN 60 — да", rc7 == want7, {k: v for k, v in rc7.items() if v != want7[k]} or rc7)

# E8. шаблон дня на стенде: заглушки python3, pip, lscpu, git; задание — make_day.render с параметрами дня 5
T = os.path.join(tmp, "tpl"); BIN = os.path.join(T, "bin"); os.makedirs(BIN); os.makedirs(os.path.join(T, "kid"))
for rel in ("docs/school/jobs/make_day.py", "docs/school/jobs/school_day.sh"):
    os.makedirs(os.path.dirname(os.path.join(T, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(T, rel))
P8 = {"NN": "5", "PREV": "gha_out/school_d04/state", "PREVSUM": "gha_out/school_d04/summary.json", "REF": "gha_out/kid6_grow/state", "SUBJ": "2", "GROWS": "29:30,35:30", "MIN": "120"}
code = "import sys; sys.path.insert(0, 'docs/school/jobs'); import make_day; sys.stdout.write(make_day.render(*sys.argv[1:]))"
job = subprocess.run([sys.executable, "-c", code, *P8.values()], cwd=T, capture_output=True, text=True, check=True).stdout
open(os.path.join(T, "job.sh"), "w").write(job)
SHIM = r"""#!/bin/bash
echo "$PWD|$*|SUBJ=${NOAH_SUBJ-unset}|GROWS=${NOAH_GROWS-unset}|FINAL=${NOAH_FINAL-unset}" >> "$SHIM_LOG"
case "$1" in
  -c) echo "numpy 0 python 0"; exit 0;;
  docs/school/jobs/make_day.py) echo "цепочка (заглушка)"; exit ${SHIM_CHAIN_RC:-0};;
  kid/test_noah.py|kid/test_noah_r1.py|kid/test_noah_r2.py|kid/test_school_boundary_r2.py|docs/school/jobs/test_make_day.py|kid/test_school_r2fix.py|kid/test_school_r3.py|kid/test_school_retry_r3.py|kid/test_school_r3fix.py|kid/test_school_r4.py|kid/test_school_r4fix.py)
    n=$(basename "$1" .py); if [ "${SHIM_FAIL:-}" = "$n" ]; then echo "ИТОГ: ЕСТЬ ПРОВАЛЫ"; exit 1; fi; echo "ИТОГ: всё прошло"; exit 0;;
  noah.py) for i in $(seq 1 ${SHIM_DAYS:-450}); do echo "{}" >> "$4/log.jsonl"; done; cp "$4/log.jsonl" "$3/log.jsonl"; cat "$4/state.npz" > "$3/noah_saw.txt"; exit 0;;
  kid/school_read.py) a=("$@"); for i in "${!a[@]}"; do if [ "${a[$i]}" = "--json" ]; then echo "{}" > "${a[$((i+1))]}"; fi; done; echo "сводка (заглушка)"; exit ${SHIM_SR_RC:-0};;
  *) echo "заглушка python3: неизвестно $*" >&2; exit 97;;
esac
"""
for nm, body in (("python3", SHIM), ("pip", "#!/bin/bash\nexit 0\n"), ("lscpu", "#!/bin/bash\necho 'Model name: стенд'\n"),
                 ("git", "#!/bin/bash\necho 0000000000000000000000000000000000000000\n")):
    p = os.path.join(BIN, nm); open(p, "w").write(body); os.chmod(p, os.stat(p).st_mode | stat.S_IEXEC)


def stand(**sh):
    for d in ("gha_out",): shutil.rmtree(os.path.join(T, d), ignore_errors=True)
    for d, mark in (("gha_out/school_d04/state", "СОСТОЯНИЕ PREV"), ("gha_out/kid6_grow/state", "СОСТОЯНИЕ REF")):
        os.makedirs(os.path.join(T, d)); open(os.path.join(T, d, "state.npz"), "w").write(mark); open(os.path.join(T, d, "meta.json"), "w").write("{}")
    os.makedirs(os.path.join(T, "gha_out/school_d05")); lg = os.path.join(T, "calls.log"); open(lg, "w").close()
    env = {"PATH": BIN + ":/usr/bin:/bin", "HOME": T, "SHIM_LOG": lg, "LANG": "C.UTF-8", **{k: str(v) for k, v in sh.items()}}
    r = subprocess.run(["bash", "job.sh", "gha_out/school_d05"], cwd=T, env=env, capture_output=True, text=True, timeout=120)
    calls = [x.split("|") for x in open(lg).read().splitlines()]
    rd = lambda f: open(os.path.join(T, "gha_out/school_d05", f)).read() if os.path.exists(os.path.join(T, "gha_out/school_d05", f)) else None
    return r.returncode, calls, rd


rc, calls, rd = stand()
cmd = [c[1].split(" ")[0] for c in calls]
want_order = ["-c", "docs/school/jobs/make_day.py", "kid/test_noah.py", "kid/test_noah_r1.py", "kid/test_noah_r2.py", "kid/test_school_boundary_r2.py",
              "docs/school/jobs/test_make_day.py", "kid/test_school_r2fix.py", "noah.py", "kid/school_read.py"]
ch = [c for c in calls if c[1].startswith("docs/school/jobs/make_day.py")]; nh = [c for c in calls if c[1].startswith("noah.py")]
sr = [c for c in calls if c[1].startswith("kid/school_read.py")]; tests = [c for c in calls if c[1].split(" ")[0] in want_order[2:8]]
cha = ch[0][1].split(" ") if ch else []
okA = (rc == 0 and [x for x in cmd if x in want_order] == [x for x in want_order if x in set(cmd)] and all(x in cmd for x in want_order)
       and cha[:2] == ["docs/school/jobs/make_day.py", "--chain"] and len(cha) == 9 and int(cha[2]) == 5 and cha[3:] == [P8[k] for k in ("PREV", "PREVSUM", "REF", "SUBJ", "GROWS", "MIN")]
       and all(c[2:] == ["SUBJ=unset", "GROWS=unset", "FINAL=unset"] for c in tests) and len(tests) == 6
       and len(nh) == 1 and nh[0][0].endswith("/kid") and nh[0][1] == "noah.py 450 ../gha_out/school_d05 ../gha_out/school_d05/state 7200"
       and nh[0][2:] == ["SUBJ=2", "GROWS=29:30,35:30", "FINAL=subject"] and rd("noah_saw.txt") == "СОСТОЯНИЕ PREV"
       and len(sr) == 1 and sr[0][1] == ("kid/school_read.py gha_out/school_d04/state gha_out/school_d05/state gha_out/school_d05/log.jsonl "
                                          "--ref gha_out/kid6_grow/state --prev gha_out/school_d04/summary.json --days 450 --json gha_out/school_d05/summary.json")  # копия автора: --days
       and (rd("days.txt") or "").strip() == "дней жизни 450 из 450: полный учебный день" and "цепочка" in (rd("chain.txt") or "")
       and not os.path.exists(os.path.join(T, "gha_out/school_d05/state/log.jsonl")) and os.path.exists(os.path.join(T, "gha_out/school_d05/log.jsonl.gz")))
check("E8а. шаблон на стенде: цепочка → шесть самопроверок (без NOAH_*) → жизнь (450 дней, бюджет 120·60, состояние PREV, NOAH_SUBJ/GROWS/FINAL) → "
      "сводка (--ref REF --prev PREVSUM); days.txt «450 из 450»; журнал сжат, в состоянии не остался", okA, (rc, calls[-3:], rd("days.txt")))
stops = {}
for name, sh in (("цепочка", {"SHIM_CHAIN_RC": 1}), ("сводка", {"SHIM_SR_RC": 1}),
                 *((t, {"SHIM_FAIL": t}) for t in ("test_noah", "test_noah_r1", "test_noah_r2", "test_school_boundary_r2", "test_make_day", "test_school_r2fix",
                                                   "test_school_r3", "test_school_retry_r3", "test_school_r3fix", "test_school_r4", "test_school_r4fix"))):  # копия автора: и три новые; с SCHOOL р4 — и две его/мои
    rc_, calls_, _ = stand(**sh); stops[name] = [rc_ != 0, name == "сводка" or not any(c[1].startswith("noah.py") for c in calls_)]
check("E8б. провал цепочки или любой из одиннадцати самопроверок — задание падает до жизни; провал сводки — код ≠ 0",
      all(v == [True, True] for v in stops.values()) and len(stops) == 13, stops)  # копия автора: было 6 самопроверок и 8 случаев; с р4 — 11 и 13
dd = {}
for n in (449, 400):
    _, _, rd_ = stand(SHIM_DAYS=n); dd[n] = (rd_("days.txt") or "").strip()
check("E8в. days.txt: 449 и 400 строк журнала — «стоп по часам»", dd == {449: "дней жизни 449 из 450: стоп по часам (предохранитель 120 минут)",
                                                                    400: "дней жизни 400 из 450: стоп по часам (предохранитель 120 минут)"}, dd)

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
