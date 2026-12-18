"""Дополнение к самопроверке школы (Независимый проверяющий, SCHOOL р4, патч): правки автора по р3 — снятие награды задним числом
при втором предмете и до первого шага дня, граница срока у снятия, поля записи снятия; Г4 на свежих наборах (среднее, а не медиана;
худшая — по всем задачам); Г4п по задаче — у всех прежних предметов, над угадыванием по длинам, по уровням малыша; страница — путь
выгрузки после «/». Ставится рядом: kid/test_school_r4.py; запуск из корня: python3 kid/test_school_r4.py [--all]   (без --all — до первого провала)
Литералы — из README §8.1, §8.11, находки р3 № 1 (n [11, 20, 2], рычаг 0,4; teacher_replay.json р3), из meta.json конца дня 3
(ступень 34, sd 1733, день 7414) и из своих заглушек, а не из проверяемого кода.
 P1. Снятие при NOAH_SUBJ=2 (так пойдёт день 5, если после дня 4 предмет сменится): функция на meta конца дня 3 — то же, что при SUBJ=1;
     день жизни (KID_DAY 64, NOAH_GROWS=29:30,35:30, NOAH_FINAL=subject) — снятие есть, переход 34 → 35 записан рычагом 0,4 без награды,
     n [11, 20, 2], рост на 35 (H 240).
 P2. Снятие до первого шага дня: день с конца дня 3 (SUBJ=1) бит в бит равен дню с той же meta, где снятие сделано заранее
     (своим вычитанием: n − 1, r − 1/796, рычаг 0,4, пометка no_reward) — веса, моменты, журнал.
 P3. Граница срока у снятия (README §8.10: «дольше срока 15 дней»): подложенная запись ступени 33 на 16 дней с наградой — снимается,
     на 15 дней — нет.
 P4. Запись снятия: день — день начала прогона (7414), fixed — с пометками no_reward и retro, cur_before 1 (0,6), cur_after 0 (0,4).
 P5. Г4 на свежих наборах: среднее 0,1867 при медиане 0,25 — не пройден; худшая 0,04 у первой задачи — не пройден.
 P6. Г4п по задаче при двух прежних предметах (NOAH_SUBJ=3): предмет 1 цел, у предмета 2 одна задача упала на 0,3 — не пройден.
 P7. Г4п по задаче — над угадыванием по длинам (guess47_len), уровни ухода — малыша и над угадыванием по длинам: заглушка, где слитое
     угадывание и угадывание по длинам различаются, а близнец — не малыш.
 P8. Страница: SRC оканчивается «…/X<путь выгрузки из phone_brain.txt>» (без «/» перед путём) — расхождение.
Копия автора (16.12.2026) с reviewer/rounds/2026-12-16_SCHOOL_4/test_school_r4.py; правок нет, кроме этой строки."""
import copy, json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
D3 = os.path.join(ROOT, "gha_out", "school_d03", "state")
tmp = tempfile.mkdtemp(prefix="school_r4_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


def life(tag, meta_edit=None, env_add=None):
    st = os.path.join(tmp, tag); out = st + "_out"; os.makedirs(st)
    shutil.copy(os.path.join(D3, "state.npz"), st); m = json.load(open(os.path.join(D3, "meta.json")))
    if meta_edit: meta_edit(m)
    json.dump(m, open(os.path.join(st, "meta.json"), "w"))
    r = subprocess.run([sys.executable, "noah.py", "1", out, st, "900"], cwd=HERE, env=dict(ENV, KID_DAY="64", **(env_add or {})), capture_output=True, text=True, timeout=900)
    return (st, out) if r.returncode == 0 else None, r


S1 = {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30", "NOAH_FINAL": "subject"}
S2 = {"NOAH_SUBJ": "2", "NOAH_GROWS": "29:30,35:30", "NOAH_FINAL": "subject"}

# P1. снятие при NOAH_SUBJ=2: функция и день жизни
q, r = sub(r"""
import json, sys
sys.path.insert(0, sys.argv[1]); import noah
m = json.load(open(sys.argv[2])); fx = noah.retro_no_reward(m); T = m["teacher"]
print(json.dumps({"F": noah.K.F, "nfix": len(fx), "n": T["n"], "arm": T["arms"][T["cur"]]}))
""", {"NOAH_SUBJ": "2"}, os.path.join(D3, "meta.json"))
res, rl = life("p1", env_add=S2)
if res:
    m1 = json.load(open(os.path.join(res[0], "meta.json"))); T1 = m1["teacher"]
    p1 = {"n": T1["n"], "arm": T1["arms"][T1["cur"]], "retro": len(T1.get("retro", [])), "last": T1["hist"][-1], "stage": m1["stage"], "H": m1.get("H")}
else: p1 = rl.stderr[-300:]
check("P1. снятие при NOAH_SUBJ=2: функция — n [11, 20, 2], рычаг 0,4; день жизни — снятие есть, переход 34 → 35 (1734 дня) рычагом 0,4"
      " без награды, n [11, 20, 2], ступень 35, H 240",
      q is not None and q["F"] == 41 and q["nfix"] == 1 and q["n"] == [11, 20, 2] and q["arm"] == .4 and isinstance(p1, dict)
      and p1["n"] == [11, 20, 2] and p1["arm"] == .4 and p1["retro"] == 1 and p1["last"] == {"stage": 34, "arm": .4, "days": 1734, "no_reward": True}
      and p1["stage"] == 35 and p1["H"] == 240, (q or r.stderr[-300:], p1))


# P2. снятие до первого шага: день с meta как есть = день с meta, где снятие сделано заранее своим вычитанием
def prefix(m):
    T = m["teacher"]; h = [x for x in T["hist"] if x["stage"] == 28 and x["days"] == 796]
    assert len(h) == 1 and T["arms"] == [.4, .6, .8]
    h[0]["no_reward"] = True; T["n"][0] -= 1; T["r"][0] -= 1 / 796; T["cur"] = 0


a, ra = life("p2a", env_add=S1); b, rb = life("p2b", prefix, S1)
same = None
if a and b:
    za, zb = np.load(os.path.join(a[0], "state.npz")), np.load(os.path.join(b[0], "state.npz"))
    same = [sorted(za.files) == sorted(zb.files) and all(np.array_equal(za[k], zb[k]) for k in za.files),
            open(os.path.join(a[1], "log.jsonl")).read() == open(os.path.join(b[1], "log.jsonl")).read()]
check("P2. снятие до первого шага дня: день с конца дня 3 = день с той же meta, где снятие сделано заранее (рычаг 0,4) — веса, моменты и журнал бит в бит",
      same == [True, True], (same, ra.stderr[-200:], rb.stderr[-200:]))

# P3–P4. граница срока у снятия; запись снятия
q, r = sub(r"""
import copy, json, sys
sys.path.insert(0, sys.argv[1]); import noah
m0 = json.load(open(sys.argv[2])); res = {}
for d in (15, 16):
    m = copy.deepcopy(m0); T = m["teacher"]; T["hist"].append({"stage": 33, "arm": .6, "days": d}); T["n"][1] += 1; T["r"][1] += 1 / d
    fx = noah.retro_no_reward(m); res[str(d)] = {"fixed": sorted([h["stage"], h["days"]] for h in fx), "n": T["n"]}
m = copy.deepcopy(m0); noah.retro_no_reward(m); rec = m["teacher"]["retro"][0]
res["rec"] = {"day": rec["day"], "fixed": rec["fixed"], "cur_before": rec["cur_before"], "cur_after": rec["cur_after"]}
print(json.dumps(res))
""", {"NOAH_SUBJ": "1"}, os.path.join(D3, "meta.json"))
check("P3. граница срока у снятия: запись ступени 33 на 16 дней с наградой — снимается вместе с 796 (n [11, 20, 2]); на 15 дней — нет (n [11, 21, 2])",
      q is not None and q["16"] == {"fixed": [[28, 796], [33, 16]], "n": [11, 20, 2]} and q["15"] == {"fixed": [[28, 796]], "n": [11, 21, 2]}, q or r.stderr[-300:])
check("P4. запись снятия: день 7414 (начало прогона), fixed — переход 28 → 29 с no_reward и retro, cur_before 1, cur_after 0",
      q is not None and q["rec"] == {"day": 7414, "fixed": [{"stage": 28, "arm": .4, "days": 796, "no_reward": True, "retro": "SCHOOL р3 № 1"}],
                                     "cur_before": 1, "cur_after": 0}, q and q.get("rec"))

STUB = r"""
import copy, json, os, sys
import numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
F = SR.K.F
def per(lv=None, g47=.1, glen=.1):
    # lv: {код: точность 4–7}; угадывание слитое g47 и по длинам glen — {код: …} или число
    p = []
    for f in range(F):
        gl = glen.get(f, .1) if isinstance(glen, dict) else glen; gs = g47.get(f, .1) if isinstance(g47, dict) else g47
        p.append({"acc17": .9, "self17": 0., "self17s": 0., "acc47": (lv or {}).get(f, .6), "guess47": gs, "guess47_len": gl, "acc10": .9, "guess10": .3})
    return p
def meas(lv=None, g47=.1, glen=.1, twin=None, fresh=None, day=1):
    p = per(lv, g47, glen); g = SR.groups(p, F - 1); pt = per(twin, g47, glen) if twin is not None else p
    m = {"day": day, "stage": F - 1, "H": 210, "subj": 2, "grows": {}, "sd": None, "kid": {"per": p, "groups": g}, "twin": {"per": pt, "groups": SR.groups(pt, F - 1)}}
    if fresh is not None: m["kid_fresh"] = {"codes": SR.SUBJ_CODES[max(SR.SUBJ_CODES)], "over_len": fresh}
    return m
chk = lambda o, pre: [v for k, v in o["checks"].items() if k.startswith(pre)][0]
"""

# P5. Г4 на свежих наборах (NOAH_SUBJ=1)
q, r = sub(STUB + r"""
cur = SR.SUBJ_CODES[1]; ref = meas(); hi = {f: .7 for f in cur}
print(json.dumps({"median": chk(SR.gate_phone(ref, meas(hi, fresh=[.25] * 4 + [.06] * 2)), "Г4 "),
                  "first_worst": chk(SR.gate_phone(ref, meas(hi, fresh=[.04] + [.5] * 5)), "Г4 "),
                  "ok": chk(SR.gate_phone(ref, meas(hi, fresh=[.25] * 5 + [.06])), "Г4 ")}))
""", {"NOAH_SUBJ": "1"})
check("P5. Г4 на свежих: среднее 0,1867 (медиана 0,25) — не пройден; худшая 0,04 у первой задачи — не пройден; среднее 0,2183, худшая 0,06 — пройден",
      q == {"median": False, "first_worst": False, "ok": True}, q or r.stderr[-300:])

# P6. Г4п по задаче при двух прежних предметах (NOAH_SUBJ=3: прежние 1 и 2, текущий 3)
q, r = sub(STUB + r"""
c1, c2, c3 = SR.SUBJ_CODES[1], SR.SUBJ_CODES[2], SR.SUBJ_CODES[3]
lvl = {f: .6 for f in c1 + c2 + c3}; ref = meas({f: .2 for f in c1 + c2 + c3})   # опора ниже ухода: решает уровень ухода
L = {"1": .5, "2": .5}; LT = {"1": [.5] * 6, "2": [.5] * 6}
end_ok = meas(lvl)   # все задачи 0,6 − 0,1 = 0,5: на уровне ухода
bad2 = dict(lvl); bad2[c2[3]] = .3; bad2.update({f: .7 for f in c2 if f != c2[3]})   # предмет 2: задача 0,5 → 0,2 (падение 0,3), среднее (5·0,6 + 0,2)/6 = 0,5333 ≥ пола 0,48
print(json.dumps({"ok": chk(SR.gate_phone(ref, end_ok, L, LT), "Г4п"), "task2": chk(SR.gate_phone(ref, meas(bad2), L, LT), "Г4п"),
                  "keys": sorted(SR.gate_phone(ref, meas(bad2), L, LT)["prev_subj_task_drop"])}))
""", {"NOAH_SUBJ": "3"})
check("P6. Г4п по задаче, два прежних предмета: оба целы — пройден; у предмета 2 задача упала на 0,3 при среднем выше пола — не пройден; ключи 1 и 2",
      q == {"ok": True, "task2": False, "keys": ["1", "2"]}, q or r.stderr[-300:])

# P7. Г4п по задаче — над угадыванием по длинам; уровни ухода — малыша, над угадыванием по длинам (NOAH_SUBJ=2)
q, r = sub(STUB + r"""
c1 = SR.SUBJ_CODES[1]; f0 = c1[0]
glen = {f0: .3}; g47 = {f0: .1}                     # у задачи f0 по длине угадывается 0,3, слитно — 0,1
ref = meas({f0: .5}, g47, glen); L = {"1": .5}; LT = {"1": [.6] + [.5] * 5}   # уровень ухода задачи f0 — 0,6 (над угадыванием по длинам)
end = meas({f0: .75}, g47, glen)                    # сейчас 0,75 − 0,3 = 0,45: падение 0,15 > 0,1; над слитым — 0,65 (роста нет)
res = {"g4p_task": chk(SR.gate_phone(ref, end, L, LT), "Г4п"), "drop": SR.gate_phone(ref, end, L, LT)["prev_subj_task_drop"]["1"]}
# уровни ухода через --prev: вчера смена предмета 1; конец вчера — малыш f0: 0,9 при угадывании по длинам 0,3 (слитое 0,1), близнец — 0,2
ye = meas({f0: .9}, g47, glen, twin={f0: .2})
MS = {"A": meas(day=10), "B": meas(day=20)}
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None
lg = os.path.join(sys.argv[2], "log_p7.jsonl")
rec = lambda d: {"day": d, "stage": F - 1, "kid": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                 "twin": {"per": [{"acc": .9, "ood": .9}] * F, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d)) for d in range(11, 21)) + "\n")
o = SR.summary("A", "B", lg, prev={"switch": {"subject": 1, "switch": True}, "end": ye})
res["left_tasks"] = o["subjects_left_tasks"].get("1")
print(json.dumps(res))
""", {"NOAH_SUBJ": "2"}, tmp)
lt = q and q.get("left_tasks")
check("P7. Г4п по задаче — над угадыванием по длинам: падение 0,15 (0,6 → 0,45) — не пройден; уровни ухода — малыша над угадыванием по длинам"
      " (0,9 − 0,3 = 0,6 у задачи 29, 0,6 − 0,1 = 0,5 у остальных)",
      q is not None and q["g4p_task"] is False and abs(q["drop"] - .15) < 1e-9 and lt is not None and len(lt) == 6
      and abs(lt[0] - .6) < 1e-12 and all(abs(x - .5) < 1e-12 for x in lt[1:]), q or r.stderr[-300:])

# P8. страница: путь выгрузки без «/» перед ним — расхождение (параметры дня 3, песочница как H6)
SB = os.path.join(tmp, "sb")
for rel in ("docs/school/jobs/make_day.py", "kid/subjects.py", "docs/school/phone_brain.txt", "apps/phone/index.html", "gha_par/school_d02.sh",
            "gha_out/school_d02/state/meta.json", "gha_out/school_d02/summary.json"):
    os.makedirs(os.path.dirname(os.path.join(SB, rel)), exist_ok=True); shutil.copy(os.path.join(ROOT, rel), os.path.join(SB, rel))
# REF и путь выгрузки — из phone_brain.txt (мозг на телефоне меняется после выгрузок; с 16.12 — не kid6)
PL = [x.strip() for x in open(os.path.join(SB, "docs/school/phone_brain.txt"), encoding="utf-8") if x.strip() and not x.startswith("#")]
P3 = ["3", "gha_out/school_d02/state", "gha_out/school_d02/summary.json", PL[0], "1", "29:30", "155"]
chain = lambda: subprocess.run([sys.executable, "docs/school/jobs/make_day.py", "--chain"] + P3, cwd=SB, env=ENV, capture_output=True, text=True, timeout=120).returncode
page = open(os.path.join(ROOT, "apps/phone/index.html"), encoding="utf-8").read(); res8 = {"real": chain()}
glued = re.sub(r"^(const SRC='[^'\n]*)/" + re.escape(PL[1]) + "';", lambda mm: mm.group(1) + "/X" + PL[1] + "';", page, count=1, flags=re.M)
open(os.path.join(SB, "apps/phone/index.html"), "w", encoding="utf-8").write(glued); res8["glued"] = chain()
check("P8. цепочка: SRC оканчивается «…/X<путь выгрузки>» (без «/» перед путём) — расхождение; страница как есть — сходится",
      glued != page and res8 == {"real": 0, "glued": 1}, res8)

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
