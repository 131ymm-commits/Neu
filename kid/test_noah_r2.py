"""Дополнение к самопроверке школы (Независимый проверяющий, SCHOOL р2, патч). Ставится рядом: kid/test_noah_r2.py; запуск из корня:
python3 kid/test_noah_r2.py [--all]   (без --all — до первого провала)
Литералы — из README §3 (коды предметов 29–34, 35–40), §8.1–8.2 (пороги 0,02; 0,1; 0,02; 0,1; 0,01; 0,2; 0,05; 0,02; смена 0,2 и 0,01),
§8.4 (доля «нового» на последней ступени — задачи текущего предмета пропорционально их ошибке на проверке учителя) и докстрингов сводки
(зерно 16122026, длины 1–7 по 100, 4–7 по 200, 10 цифр 300), а не из проверяемого кода. Что ловит (мутанты р2, reviewer/rounds/2026-12-16_SCHOOL_2/):
 K1. new_task: на последней ступени — тот же поток, что независимый выбор rng.choice(коды предмета, p = ошибка / сумма), 3000 раз подряд;
     не на последней — сама ступень, поток не тронут;
 K2. жизнь зовёт new_task на доле «нового»: ступень и ошибка начала суток (с точностью до нормировки) доходят до неё, её ответ идёт в пачку дня;
 K3. жизнь на предпоследней ступени: NOAH_FINAL=subject и без него — бит в бит; на последней — различаются;
 S1. сводка на настоящем мозге (конец дня 2): угадывание по длинам и знаковый самообман по задачам, средние и минимумы предметов — пересчётом;
 S2. ворота второй редакции на заглушках настоящей формы: худшая задача — последняя прежняя (23) и клетка [1][1]; слабая задача — последняя
     в предмете; Г4п по среднему (не по минимуму); Г3 — по обрезанному; поля худших и знакового самообмана;
 S3. смена предмета при неравных задачах: освоение по минимуму, порог 0,2 (минимум 0,15 — нет), застой по среднему, падение — тоже застой;
 S4. причины открытия на записях настоящей формы (35 задач в per): точность ступени, а не последней задачи; 0,95 на 15-й день — освоение,
     0,87 на 15-й — срок;
 S5. сводка из командной строки на настоящих состояниях (начало — конец дня 1, конец — конец дня 2, опора kid6, --prev со вчерашним застоем):
     ворота v2 против опоры, первая редакция против начала, смена против начала и с --prev, последняя ступень по журналу, печать = json;
 S6. проводка summary на заглушках мер: какая мера идёт в какие ворота и в смену (опора, начало, конец различны и меняют решения);
 S7. точно на пороге (значения float ровно равны порогу): «≤» и «≥» README, а не строгие (рост ровно 0,01 — не застой).
Копия автора: правки 16.12.2026 (SCHOOL р4 № 2), помечены. S5 — «вчера застой» задаётся и через delta вчерашней сводки (сводка его пересчитывает).
S6 — учебный день заглушки 450 дней (конец — день 460, журнал 11–460): порог застоя берёт дни мер, при 10 днях рост 0,005 застоем не был бы."""
import gzip, json, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state"); D1 = os.path.join(ROOT, "gha_out", "school_d01", "state")
D2 = os.path.join(ROOT, "gha_out", "school_d02", "state"); V2 = os.path.join(ROOT, "gha_out", "school_d01_v2", "summary.json")
LOG2 = os.path.join(ROOT, "gha_out", "school_d02", "log.jsonl.gz")
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
tmp = tempfile.mkdtemp(prefix="noah_r2_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


# K1. new_task — независимый выбор тем же потоком (предмет 2: коды 35–40, последняя ступень 40)
q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import noah
err = np.full(41, .5); err[35:41] = [.03, .12, .32, .52, .72, .92]
a, b = np.random.default_rng(7), np.random.default_rng(7); codes = np.arange(35, 41); e = err[35:41]
same = all(noah.new_task(a, 40, err) == int(b.choice(codes, p=e / e.sum())) for _ in range(3000))
c = np.random.default_rng(8); s0 = json.dumps(c.bit_generator.state)
other = [noah.new_task(c, s, err) for s in (39, 35, 34, 0)]
print(json.dumps({"same": bool(same), "other": other, "untouched": json.dumps(c.bit_generator.state) == s0}))
""", {"NOAH_SUBJ": "2", "NOAH_FINAL": "subject"})
check("K1. new_task на последней ступени (40) = rng.choice(35–40, p = ошибка/сумма) 3000 раз подряд; ступени 39, 35, 34, 0 — сама ступень, поток не тронут",
      q == {"same": True, "other": [39, 35, 34, 0], "untouched": True}, q or r.stderr[-300:])

# K2, K3. жизнь (1 сутки, KID_DAY 320) с kid6 на ступени предмета 1; проверка учителя подменена заданной (ошибки задач предмета различны)
LIFE = r"""
import json, os, sys, shutil, numpy as np
sys.path.insert(0, sys.argv[1]); import noah; K = noah.K; tmp, kid6, stage, rec_on = sys.argv[2], sys.argv[3], int(sys.argv[4]), sys.argv[5] == "1"
st = os.path.join(tmp, f"life_{stage}_{os.environ.get('NOAH_FINAL', 'off')}_{int(rec_on)}"); os.makedirs(st)
for f in ("state.npz", "meta.json"): shutil.copy(os.path.join(kid6, f), st)
m = json.load(open(os.path.join(st, "meta.json"))); m.update(stage=stage, sd=0); json.dump(m, open(os.path.join(st, "meta.json"), "w"))
acc = [.97] * 29 + [.99, .9, .7, .5, .3, .1]
K.evaluate = lambda net, tests: [{"acc": acc[f], "self": 0., "ood": .5} for f in range(K.F)]
calls, tasks = [], []
if rec_on:
    orig = noah.new_task
    def rec(rng, s, err): calls.append([int(s), [float(x) for x in err]]); orig(rng, s, err); return 29
    noah.new_task = rec
load0 = K.load
def load(p):
    nets, meta = load0(p); stp = nets["kid"].step
    def step(X, Y, w, lr, ewc=0.):
        if lr != 5e-4: tasks.extend(int(t) for t in X[0, :, 20:].argmax(1))
        return stp(X, Y, w, lr, ewc)
    nets["kid"].step = step; return nets, meta
K.load = load
noah.run(1, st + "_out", st, 1e9)
z = np.load(os.path.join(st, "state.npz")); log = open(os.path.join(st, "log.jsonl")).read()
print(json.dumps({"calls": calls, "tasks": tasks, "fp": float(sum(float(np.abs(z[k]).sum()) for k in z.files)), "log": log, "pnew": m["teacher"]["arms"][m["teacher"]["cur"]]}))
"""
E1 = {"NOAH_SUBJ": "1", "NOAH_FINAL": "subject", "KID_DAY": "320"}
want_err = np.array([1 - a + .02 for a in [.97] * 29 + [.99, .9, .7, .5, .3, .1]])
q, r = sub(LIFE, E1, tmp, KID6, "34", "1")
if q:
    cl = q["calls"]; t = q["tasks"]; norm = lambda v: np.array(v) / np.sum(v)
    k2 = (len(cl) > 0 and all(c[0] == 34 for c in cl) and all(len(c[1]) == 35 and np.allclose(norm(c[1]), norm(want_err), rtol=0, atol=1e-12) for c in cl)
          and len(t) == 320 and t.count(29) >= len(cl) and 0.2 < len(cl) / 320 < 1.0)
else: k2, cl, t = False, [], []
check("K2. жизнь на последней ступени (34): new_task зовётся на доле «нового» со ступенью 34 и ошибкой начала суток; её ответ (29) — в пачках дня",
      k2, (len(cl), t.count(29) if t else None, r.stderr[-300:]))
q, r = sub(LIFE, E1, tmp, KID6, "33", "1")
check("K2б. на предпоследней ступени (33) new_task получает ступень 33", q is not None and len(q["calls"]) > 0 and all(c[0] == 33 for c in q["calls"]), r.stderr[-300:] if not q else len(q["calls"]))
res = {}
for stage in ("33", "34"):
    for fin in ("subject", None):
        e = dict(E1); e.pop("NOAH_FINAL")
        if fin: e["NOAH_FINAL"] = fin
        q, r = sub(LIFE, e, tmp, KID6, stage, "0"); res[(stage, fin)] = q
k3 = all(res.values()) and res[("33", "subject")]["fp"] == res[("33", None)]["fp"] and res[("33", "subject")]["log"] == res[("33", None)]["log"] \
    and res[("33", "subject")]["tasks"] == res[("33", None)]["tasks"] and res[("34", "subject")]["tasks"] != res[("34", None)]["tasks"]
c34 = [x for x in (res[("34", None)] or {}).get("tasks", [])]
check("K3. ступень 33: с NOAH_FINAL=subject и без — бит в бит (веса, журнал, пачки дня); ступень 34: пачки дня различаются (без флага «новое» — только 34)",
      k3 and c34.count(34) > 0.2 * 320, [k for k, v in res.items() if v is None])

# S1. сводка на настоящем мозге (конец дня 2), пересчёт новых полей; S2–S4 — функции сводки на заглушках настоящей формы
q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR; K = SR.K
rng = np.random.default_rng(16122026); S = []
for f in range(35):
    S.append(([K.batch(rng, [f] * 100, nd=d) for d in range(1, 8)], [K.batch(rng, [f] * 200, nd=d) for d in range(4, 8)], K.batch(rng, [f] * 300, nd=10)))
m = SR.measure(sys.argv[2], SR.sets()); nets, meta = K.load(sys.argv[2]); n = nets["kid"]; bad = []
for f, (s17, s47, _) in enumerate(S):
    P = np.concatenate([n.fwd(X)[1] for X, _ in s17]); Y = np.concatenate([y for _, y in s17])
    s = float(P.max(1).mean() - (P.argmax(1) == Y).mean())
    gl = float(np.mean([np.bincount(y, minlength=10).max() / 200 for _, y in s47]))
    p = m["kid"]["per"][f]
    if abs(p["self17s"] - s) > 1e-6: bad.append(("self17s", f, p["self17s"], s))   # суммы float32 по длинам против среднего по всем: расхождение ~1e-7
    if abs(p["guess47_len"] - gl) > 1e-12: bad.append(("guess47_len", f, p["guess47_len"], gl))
per = m["kid"]["per"]; g = m["kid"]["groups"]["subj1"]; ov = [per[f]["acc47"] - per[f]["guess47_len"] for f in range(29, 35)]
if abs(g["over_len"] - sum(ov) / 6) > 1e-12: bad.append(("over_len", g["over_len"], sum(ov) / 6))
if abs(g["min_over_len"] - min(ov)) > 1e-12: bad.append(("min_over_len", g["min_over_len"], min(ov)))
so = sum(per[f]["self17s"] for f in range(meta["stage"] + 1)) / (meta["stage"] + 1)
if abs(m["kid"]["groups"]["self_open_s"] - so) > 1e-12: bad.append(("self_open_s", m["kid"]["groups"]["self_open_s"], so))
print(json.dumps({"bad": [str(b) for b in bad], "stage": meta["stage"]}))
""", {"NOAH_SUBJ": "1"}, D2)
check("S1. конец дня 2: угадывание по длинам 4–7 (по 200) и знаковый самообман 1–7 по задачам; среднее и минимум предмета 1; знаковый самообман открытых — пересчётом",
      q is not None and q["bad"] == [] and q["stage"] == 34, q or r.stderr[-300:])

q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
def per(old=None, mm=None, s1=None, s2=None, self17=0., self17s=0.):
    p = [{"acc17": .9, "self17": self17, "self17s": self17s, "acc47": .5, "guess47": .3, "guess47_len": .25, "acc10": .9, "guess10": .3} for _ in range(41)]
    for f, v in (old or {}).items(): p[f]["acc10"] = v
    for f, v in (mm or {}).items(): p[f]["acc47"] = v
    for f, v in zip(range(29, 35), s1 or [.75] * 6): p[f]["acc47"] = v
    for f, v in zip(range(35, 41), s2 or [.75] * 6): p[f]["acc47"] = v
    return p
M = lambda p: {"kid": {"per": p, "groups": SR.groups(p, 40)}}
R = M(per()); out = {}
out["g1_last"] = [SR.gate_phone(R, M(per(old={23: .9 - .101})))["pass"], SR.gate_phone(R, M(per(old={23: .9 - .099})))["pass"]]
out["g2_11"] = [SR.gate_phone(R, M(per(mm={24: .53, 25: .53, 26: .53, 27: .53, 28: .5 - .101})))["pass"], SR.gate_phone(R, M(per(mm={24: .53, 25: .53, 26: .53, 27: .53, 28: .5 - .099})))["pass"]]
out["g4_last"] = [SR.gate_phone(R, M(per(s2=[.8] * 5 + [.2999])))["pass"], SR.gate_phone(R, M(per(s2=[.8] * 5 + [.3001])))["pass"]]
# Г4п по среднему: у опоры предмет 1 неравный (над угадыванием 0,05; 0,7; 0,7; 0,4; 0,4; 0,25 — среднее 0,41667, минимум 0,05);
# конец: как у опоры — да; 0,4 у каждой — да (не ниже 0,39667); 0,39 у каждой — нет; 0,25 у каждой — нет
Rn = M(per(s1=[.3, .95, .95, .65, .65, .5])); out["g4p_mean"] = [SR.gate_phone(Rn, M(per(s1=[.3, .95, .95, .65, .65, .5])))["pass"],
    SR.gate_phone(Rn, M(per(s1=[.65] * 6)))["pass"], SR.gate_phone(Rn, M(per(s1=[.64] * 6)))["pass"], SR.gate_phone(Rn, M(per(s1=[.5] * 6)))["pass"]]
# Г3: обрезанный 0,02 по задачам, знаковый −0,01 — по README Г3 — обрезанный (≤ 0,01) → не пройден
out["g3_clip"] = SR.gate_phone(R, M(per(self17=.02, self17s=-.01)))["pass"]
g = SR.gate_phone(R, M(per(old={7: .8}, mm={26: .41}, self17s=-.004)))
out["fields"] = [g["worst_old10_task"], round(g["worst_old10_drop"], 12), round(g["worst_mm47_drop"], 12), round(g["self_open_signed"], 12)]
# S3. смена предмета: неравные задачи
sw = lambda a, b, prev=None: SR.switch(M(per(s2=a)), M(per(s2=b)), prev)
P2 = {"switch": {"subject": 2, "stall_today": True}}
out["switch"] = [sw([.75] * 6, [.9] * 5 + [.35])["mastery"], sw([.75] * 6, [.9] * 5 + [.4501])["mastery"], sw([.75] * 6, [.9] * 5 + [.4])["mastery"],
                 sw([.5] * 6, [.5] * 5 + [.9])["stall_today"], round(sw([.5] * 6, [.5] * 5 + [.9])["delta"], 12),
                 sw([.9, .9, .9, .9, .9, .3], [.9, .9, .9, .9, .9, .35], P2)["switch"], sw([.5] * 6, [.45] * 6)["stall_today"]]
# S4. причины открытия на записях настоящей формы
mk = lambda st, a_st, days, unl: {"day": 7, "stage": st, "unlocked": unl, "teacher": {"days": days}, "kid": {"per": [{"acc": .1} for _ in range(35)][:st] + [{"acc": a_st}] + [{"acc": .99} for _ in range(35 - st - 1)]}}
u = SR.unlocks([mk(30, .95, 15, "u31"), mk(31, .5, 15, "u32"), mk(29, .91, 2, "u30"), mk(32, .87, 15, "u33")])
out["unlocks"] = [[x["reason"], round(x["acc"], 6)] for x in u]
print(json.dumps(out))
""", {"NOAH_SUBJ": "2"})
check("S2а. Г1 v2: потеря задачи 23 на 0,101 — не пройден, на 0,099 — пройден", q is not None and q["g1_last"] == [False, True], q or r.stderr[-300:])
check("S2б. Г2 v2: потеря клетки [1][1] на 0,101 — не пройден, на 0,099 — пройден", q is not None and q["g2_11"] == [False, True], q)
check("S2в. Г4 v2: последняя задача предмета 0,0499 над угадыванием — не пройден, 0,0501 — пройден", q is not None and q["g4_last"] == [False, True], q)
check("S2г. Г4п по среднему предмета (у опоры среднее 0,41667, минимум 0,05): как у опоры — да; 0,4 у каждой — да; 0,39 — нет; 0,25 — нет",
      q is not None and q["g4p_mean"] == [True, True, False, False], q)
check("S2д. Г3 v2 — по обрезанному самообману (0,02 по задачам — не пройден, хотя знаковый −0,01)", q is not None and q["g3_clip"] is False, q)
check("S2е. поля: худшая прежняя — 7 (потеря 0,1), худшая матрица — 0,09, знаковый самообман конца — −0,004",
      q is not None and q["fields"] == [7, .1, .09, -.004], q)
check("S3. смена: освоение по минимуму (0,1 — нет; 0,2001 — да; 0,15 — нет); застой по среднему (одна задача +0,4 → среднее +0,0667, не застой); "
      "вчера застой, сегодня +0,00833 — смена; падение на 0,05 — застой", q is not None and q["switch"] == [False, True, False, False, round(.4 / 6, 12), True, True], q)
check("S4. причины открытия: 0,95 на 15-й день — освоение; 0,5 и 0,87 на 15-й — срок (порог 0,9); точность — ступени, а не последней задачи",
      q is not None and q["unlocks"] == [["освоение", .95], ["срок", .5], ["освоение", .91], ["срок", .87]], q)

# S6. проводка summary на заглушках мер (без сетей): опора ≠ начало, и ворота обеих редакций и смена дают разное против опоры и против начала
q, r = sub(r"""
import copy, json, os, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
def per(old10, mm47, s1):
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .5, "guess47": .1, "guess47_len": .25, "acc10": old10, "guess10": .3} for _ in range(35)]
    for f in range(24, 29): p[f]["acc47"] = mm47
    for f, v in zip(range(29, 35), s1): p[f]["acc47"] = v
    return p
def meas(day, old10, mm47, s1, stage=34):
    p = per(old10, mm47, s1); g = SR.groups(p, stage)
    return {"day": day, "stage": stage, "H": 210, "subj": 1, "grows": {}, "kid": {"per": p, "groups": g}, "twin": {"per": p, "groups": g}}
MS = {"START": meas(10, .90, .50, [.35, .5, .5, .5, .5, .47]), "REF": meas(1, .96, .60, [.35] + [.3] * 5, 28),
      "END": meas(460, .91, .55, [.35] + [.5] * 5)}  # копия автора (SCHOOL р4 № 2): конец — день 460 (учебный день 450 дней; было 20)   # предмет 1 «точность 4–7 − угадывание по длинам»: начало 0,22; опора 0,0583; конец 0,225 (минимум 0,1)
SR.measure = lambda path, S: copy.deepcopy(MS[path]); SR.sets = lambda seed=16122026: None   # как настоящая мера: каждый раз новый объект
lg = os.path.join(sys.argv[2], "log_s6.jsonl")
rec = lambda d, st: {"day": d, "stage": st, "kid": {"per": [{"acc": .9, "ood": .9}] * 35, "ignorance": .1, "self_deception": 0., "forgetting": 0.},
                     "twin": {"per": [{"acc": .9, "ood": .9}] * 35, "ignorance": .1, "self_deception": 0., "forgetting": 0.}}
open(lg, "w").write("\n".join(json.dumps(rec(d, 33 if d < 13 else 34)) for d in range(11, 461)) + "\n")  # копия автора: дни 11–460 (было 11–20)
o = SR.summary("START", "END", lg, ref="REF", prev={"switch": {"subject": 1, "stall_today": True}})
o2 = SR.summary("START", "END", lg, ref="START", prev=None)   # опора = начало дня (день 1 школы): мера не повторяется, поле помечено
print(json.dumps({"gate": list(o["gate"]["checks"].values()), "gp": list(o["gate_phone"]["checks"].values()),
                  "sw": [o["switch"]["stall_today"], o["switch"]["switch"], round(o["switch"]["delta"], 9)], "ref": o["ref"], "last": o["last_stage"], "ref_start": o2["ref"], "ref_measure_none": o2["ref_measure"] is None,
                  "gp_start": list(o2["gate_phone"]["checks"].values())}))
""", {"NOAH_SUBJ": "1"}, tmp)
check("S6. проводка сводки (заглушки мер): первая редакция — против начала [да×4]; вторая — против опоры [нет, нет, да, да, да]; смена — против начала "
      "(+0,005, застой; против опоры было бы +0,167) и с вчерашним застоем того же предмета — смена; поле опоры; последняя ступень — дни 13–460 (копия автора: было 13–20); "
      "опора = начало: мера не повторяется, поле ref помечено is_start, вторая редакция против начала",
      q == {"gate": [True, True, True, True], "gp": [False, False, True, True, True], "sw": [True, True, .005], "ref": {"path": "REF", "day": 1, "H": 210},
            "last": {"first_day": 13, "days": 448}, "ref_start": {"path": "START", "day": 10, "H": 210, "is_start": True}, "ref_measure_none": True,
            "gp_start": [True, True, True, True, True]}, q or r.stderr[-300:])

# S7. ровно на границе (float точно равен порогу): «≤ 0,1», «≥ 0,05», «≥ 0,2» — пройдено; рост ровно 0,01 — не застой (README §8.1–8.2)
q, r = sub(r"""
import json, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
def meas(mm=None, s1=None, stage=34):
    p = [{"acc17": .9, "self17": 0., "self17s": 0., "acc47": .6, "guess47": .1, "guess47_len": .0, "acc10": .9, "guess10": .3} for _ in range(35)]
    for f, v in (mm or {}).items(): p[f]["acc47"] = v
    for f, v in (s1 or {}).items(): p[f]["acc47"] = v
    return {"kid": {"per": p, "groups": SR.groups(p, stage)}}
S1 = range(29, 35)
r_ = meas(mm={24: .6, 25: .6, 26: .6, 27: .6, 28: .1}, s1={f: .5 for f in S1}); b_ = meas(mm={24: .65, 25: .65, 26: .65, 27: .65, 28: 0.}, s1={f: .5 for f in S1})
g2 = [v for k, v in SR.gate_phone(r_, b_)["checks"].items() if k.startswith("Г2 ")][0]
b4 = meas(s1={**{f: .5 for f in S1}, 34: .05})
g4 = [v for k, v in SR.gate_phone(meas(), b4)["checks"].items() if k.startswith("Г4 ")][0]
sw_m = SR.switch(meas(s1={f: .5 for f in S1}), meas(s1={**{f: .6 for f in S1}, 31: .2}))
a0 = meas(s1={f: 0. for f in S1}); a1 = meas(s1={**{f: 0. for f in S1}, 30: .06})
sw_s = SR.switch(a0, a1)
po = [{"acc17": .9, "self17": 0., "self17s": (-.01 if f <= 28 else .5), "acc47": .6, "guess47": .1, "guess47_len": .0, "acc10": .9, "guess10": .3} for f in range(35)]
so = SR.groups(po, 28)["self_open_s"]
print(json.dumps({"so": so, "g2": g2, "wm": SR.gate_phone(r_, b_)["worst_mm47_drop"], "g4": g4, "min": b4["kid"]["groups"]["subj1"]["min_over_len"],
                  "mastery": sw_m["mastery"], "mmin": sw_m["min_over_len"], "stall": sw_s["stall_today"], "d": sw_s["delta"]}))
""", {"NOAH_SUBJ": "1"})
check("S7. точно на пороге: Г2 клетка потеряла 0,1 — пройден; Г4 задача 0,05 — пройден; минимум 0,2 — освоен; рост ровно 0,01 — не застой",
      q is not None and q["wm"] == .1 and q["min"] == .05 and q["mmin"] == .2 and q["d"] == .01 and q["g2"] is True and q["g4"] is True
      and q["mastery"] is True and q["stall"] is False, q or r.stderr[-300:])
check("S7б. знаковый самообман открытых — по задачам 0–28 на ступени 28 (у закрытых 29–34 — +0,5): −0,01", q is not None and abs(q["so"] + .01) < 1e-12, q)

# S5. сводка из командной строки на настоящих состояниях: начало — конец дня 1, конец — конец дня 2, опора kid6, --prev — пересчёт дня 1
# с «вчера застой» (того же предмета); журнал — журнал дня 2
lg = os.path.join(tmp, "log2.jsonl"); open(lg, "w").write(gzip.open(LOG2, "rt").read())
pv = json.load(open(V2)); pv["switch"]["stall_today"] = True; pv["switch"]["delta"] = 0.0; pvp = os.path.join(tmp, "prev.json"); json.dump(pv, open(pvp, "w"))  # копия автора (SCHOOL р4 № 2): вчерашний застой сводка пересчитывает из delta и дней мер — «вчера застой» задаётся и через delta
js = os.path.join(tmp, "s5.json")
r = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), D1, D2, lg, "--ref", KID6, "--prev", pvp, "--json", js], cwd=ROOT,
                   env=dict(ENV, NOAH_SUBJ="1"), capture_output=True, text=True, timeout=1800)
o = json.load(open(js)) if r.returncode == 0 and os.path.exists(js) else None
if o:
    S1 = range(29, 35); OLD = range(24); MM = range(24, 29)
    ov = lambda m: [m["kid"]["per"][f]["acc47"] - m["kid"]["per"][f]["guess47_len"] for f in S1]
    mean = lambda m, fs, k: sum(m["kid"]["per"][f][k] for f in fs) / len(fs)
    R, A, B = o["ref_measure"], o["start"], o["end"]
    g1 = mean(B, OLD, "acc10") >= mean(R, OLD, "acc10") - .02 and max(R["kid"]["per"][f]["acc10"] - B["kid"]["per"][f]["acc10"] for f in OLD) <= .1
    g2 = mean(B, MM, "acc47") >= mean(R, MM, "acc47") - .02 and max(R["kid"]["per"][f]["acc47"] - B["kid"]["per"][f]["acc47"] for f in MM) <= .1
    g4 = sum(ov(B)) / 6 >= .2 and min(ov(B)) >= .05
    gp = list(o["gate_phone"]["checks"].values())
    d = sum(ov(B)) / 6 - sum(ov(A)) / 6
    L = [json.loads(x) for x in open(lg)]
    f1 = [mean(B, OLD, "acc10") >= mean(A, OLD, "acc10") - .02, mean(B, MM, "acc47") >= mean(A, MM, "acc47") - .02]
    good = (R["day"] == 5640 and A["day"] == 6289 and B["day"] == 6782 and gp[0] == g1 and gp[1] == g2 and gp[3] == g4
            and abs(o["switch"]["delta"] - d) < 1e-12 and o["switch"]["stall_prev"] is True and o["switch"]["stall_today"] == (d < .01)
            and o["switch"]["switch"] == (min(ov(B)) >= .2 or d < .01)
            and list(o["gate"]["checks"].values())[:2] == f1
            and abs(o["gate_phone"]["worst_old10_drop"] - max(R["kid"]["per"][f]["acc10"] - B["kid"]["per"][f]["acc10"] for f in OLD)) < 1e-12
            and abs(o["gate_phone"]["worst_mm47_drop"] - max(R["kid"]["per"][f]["acc47"] - B["kid"]["per"][f]["acc47"] for f in MM)) < 1e-12
            and o["last_stage"] == {"first_day": min(x["day"] for x in L if x["stage"] == 34), "days": sum(x["stage"] == 34 for x in L)})
    txt2 = [ln for ln in r.stdout.splitlines() if ln.startswith("Ворота телефона, вторая редакция")]
    txtsw = [ln for ln in r.stdout.splitlines() if ln.startswith("Смена предмета")]
    text_ok = (len(txt2) == 1 and ("НЕ ПРОЙДЕНЫ" in txt2[0]) == (not o["gate_phone"]["pass"]) and len(txtsw) == 1
               and txtsw[0].rstrip().endswith("менять — " + ("да" if o["switch"]["switch"] else "нет")))
else: good = text_ok = False
check("S5. сводка из командной строки (настоящие состояния): ворота v2 — против опоры kid6; первая редакция — против начала; смена — против начала, "
      "вчерашний застой из --prev доходит; последняя ступень — по журналу", good, r.stderr[-300:])
check("S5б. печать сводки о воротах v2 и смене совпадает с json", text_ok, r.stdout[-300:] if not text_ok else "")
shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
