"""Дополнение к самопроверке школы (Независимый проверяющий, SCHOOL р1, патч). Ставится рядом: kid/test_noah_r1.py; запуск из корня:
python3 kid/test_noah_r1.py [--all]   (без --all — до первого провала)
Литералы — из README §4, §6 и докстрингов (зерно 16122026, длины 1–7 / 4–7 / 10, 100 / 200 / 300 примеров, пороги 0,02 / 0,02 / 0,01 / 0,2,
коды групп 0–23, 24–28, 29–34, 35–40, формула роста «входы N(0, IN^−½), рекуррентные N(0, (H+k)^−½)», зёрна [день, ступень, 4558 / 4559]),
а не из проверяемого кода. Что ловит (мутанты р1, `reviewer/rounds/2026-12-16_SCHOOL_1/`):
 A. tasks(n) на n = 0…4;  B. add_fresh на настоящих формах (IN 55, H 180, k 30): новые веса по формуле, t Adam прежний, порядок ключей;
 C. grow_more на настоящем kid6: зёрна, тень, H в meta, запись роста при втором росте;  D. жизнь с NOAH_GROWS=29:20, журнал в out;
 E. предмет 2 (коды 35–40) и сводка по нему;  F. отказы роста и предметов с текстом;  G. ветвь открытия урока (учитель) и тень дня 5630 —
 бит в бит с kid2.py;  G2. вход в ступень 24 без записи grown (рост kid2) — бит в бит с kid2.py;  H. в процессе: отбор памяти (KID_DAY 320, MEMN 320) и бюджет по поддельным часам — бит в бит с kid2.run;
 I. правила открытия урока на границах (точно 0,9; 15 дней) и три открытия за 3 дня — сводка по ним;
 J. сводка: независимый пересчёт всех мер, групп и ворот; ход дня на 24 точках журнала; текст ворот; ворота с двумя предметами и без."""
import json, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state")
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
S1 = {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30"}
tmp = tempfile.mkdtemp(prefix="noah_r1_"); FAILFAST = "--all" not in sys.argv; ok = True


def check(name, cond, extra=""):
    global ok
    ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{str(extra)[:400]}]" if extra else ""), flush=True)
    if not cond and FAILFAST: shutil.rmtree(tmp, ignore_errors=True); print("ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(1)


def sub(code, env_add=None, *args):
    r = subprocess.run([sys.executable, "-c", code, HERE, *args], env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)
    try: return json.loads(r.stdout.strip().splitlines()[-1]), r
    except Exception: return None, r


def prep(name, meta_edit=None, src=KID6):
    st = os.path.join(tmp, name); os.makedirs(st)
    for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(src, fn), st)
    if meta_edit:
        m = json.load(open(os.path.join(st, "meta.json"))); m.update(meta_edit); json.dump(m, open(os.path.join(st, "meta.json"), "w"), ensure_ascii=False, indent=1)
    return st


def life(prog, days, st, env_add=None):
    return subprocess.run([sys.executable, prog, str(days), st + "_out", st], cwd=HERE, env=dict(ENV, **(env_add or {})), capture_output=True, text=True, timeout=1800)


def same_state(s1, s2):
    z1, z2 = np.load(os.path.join(s1, "state.npz")), np.load(os.path.join(s2, "state.npz"))
    arr = sorted(z1.files) == sorted(z2.files) and all(np.array_equal(z1[k], z2[k]) for k in z1.files)
    rd = lambda s, f: open(os.path.join(s, f)).read() if os.path.exists(os.path.join(s, f)) else None
    return arr, rd(s1, "meta.json") == rd(s2, "meta.json"), rd(s1, "log.jsonl") == rd(s2, "log.jsonl") and bool(rd(s1, "log.jsonl"))


# A. предметы по n
import subjects
check("A. tasks(n) для n = 0…4 — 0, 6, 12, 17, 22 задачи; first_code 29, 35, 41, 46",
      [len(subjects.tasks(n)) for n in range(5)] == [0, 6, 12, 17, 22] and [subjects.first_code(k) for k in (1, 2, 3, 4)] == [29, 35, 41, 46])

# B. add_fresh на настоящих формах
q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import kid2, noah
from gru import GRU
kid2.H, kid2.IN = 180, 55; rr = np.random.default_rng(11); n = GRU(rr)
for k in n.p: n.p[k] = rr.normal(0, .3, n.p[k].shape).astype(np.float32)
for at in ("m", "v", "fisher", "anchor"): setattr(n, at, {k: np.abs(rr.normal(0, 1e-3, v.shape)).astype(np.float32) for k, v in n.p.items()})
n.t = 12345; order = list(n.p); Hn = noah.add_fresh(n, np.random.default_rng(5), 30)
e = np.random.default_rng(5); R = {k: e.normal(0, 55 ** -.5, (55, 30)).astype(np.float32) for k in ("Wz", "Wr", "Wn")}
R.update({k: e.normal(0, 210 ** -.5, (210, 30)).astype(np.float32) for k in ("Uz", "Ur", "Un")})
print(json.dumps({"Hn": Hn, "t": n.t, "new": all(np.array_equal(n.p[k][:, 180:], R[k]) for k in R),
                  "anchor": all(np.array_equal(n.anchor[k][:, 180:], R[k]) for k in R),
                  "order": all(list(getattr(n, at)) == order for at in ("p", "m", "v", "fisher", "anchor"))}))
""")
check("B. add_fresh (IN 55, H 180, k 30): новые входы N(0, 55^−½), рекуррентные N(0, 210^−½) из того же потока; якорь = они; t Adam прежний; порядок ключей прежний",
      q == {"Hn": 210, "t": 12345, "new": True, "anchor": True, "order": True}, q or r.stderr[-300:])

# C. grow_more на настоящем kid6
q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import noah; K = noah.K
nets, meta = K.load(sys.argv[2]); meta["stage"] = 29; day = meta["day"]
e0 = {k: v.copy() for k, v in nets["kid"].ema.items()}; t0 = {w: nets[w].t for w in nets}
out = noah.grow_more(nets, meta, 30)
def R(seed):
    e = np.random.default_rng(seed); r = {k: e.normal(0, 55 ** -.5, (55, 30)).astype(np.float32) for k in ("Wz", "Wr", "Wn")}
    r.update({k: e.normal(0, 210 ** -.5, (210, 30)).astype(np.float32) for k in ("Uz", "Ur", "Un")}); return r
Rk, Rt = R([day, 29, 4558]), R([day, 29, 4559]); E = nets["kid"].ema
ema_new = all(np.array_equal(E[k][:, 180:], nets["kid"].p[k][:, 180:]) for k in Rk) and not E["Wo"][180:].any() and all(not E[k][180:].any() for k in ("bz", "br", "bn"))
ema_old = all(np.array_equal(E[k][:, :180], e0[k]) for k in ("Wz", "Wr", "Wn")) and all(np.array_equal(E[k][:180, :180], e0[k]) and not E[k][180:, :180].any() for k in ("Uz", "Ur", "Un")) \
    and all(np.array_equal(E[k][:180], e0[k]) for k in ("bz", "br", "bn", "Wo")) and np.array_equal(E["bo"], e0["bo"])
res = {"kid": all(np.array_equal(nets["kid"].p[k][:, 180:], Rk[k]) for k in Rk), "twin": all(np.array_equal(nets["twin"].p[k][:, 180:], Rt[k]) for k in Rt),
       "ema_new": ema_new, "ema_old": ema_old, "t": all(nets[w].t == t0[w] for w in nets), "H": [int(K.H), meta["H"], out["kid"]["H"], out["twin"]["H"]],
       "g29": [meta["grows"]["29"]["k"], meta["grows"]["29"]["day"] == day]}
meta["stage"] = 35; noah.grow_more(nets, meta, 20)
res.update(keys=sorted(meta["grows"]), k35=meta["grows"]["35"]["k"], H2=[int(K.H), meta["H"]])
print(json.dumps(res))
""", S1, KID6)
check("C. grow_more на kid6: зёрна [день, 29, 4558/4559], тень растёт теми же нейронами (старое в тени прежнее), t прежний, H 210 в K и meta; второй рост — запись 29 цела, k 20, H 230",
      q == {"kid": True, "twin": True, "ema_new": True, "ema_old": True, "t": True, "H": [210, 210, 210, 210], "g29": [30, True], "keys": ["29", "35"], "k35": 20, "H2": [230, 230]},
      q or r.stderr[-300:])

# F. отказы (быстрые: замок при импорте)
for grows, why in (("35:30", "ступень F"), ("28:30", "ступень 28"), ("29:0", "доза 0")):
    r = life("noah.py", 1, prep(f"bad_{grows.replace(':', '_')}"), {"NOAH_SUBJ": "1", "NOAH_GROWS": grows})
    check(f"F. отказ: NOAH_GROWS={grows} при NOAH_SUBJ=1 ({why})", r.returncode != 0 and "рост — только на входе в предмет школы" in r.stderr, r.stderr[-200:])

# J0. сводка: единицы без жизни — ход дня на 24 точках, ворота с двумя предметами, без предмета, раздельные пороги
q, r = sub(r"""
import json, sys
sys.path.insert(0, sys.argv[1]); import school_read as SR
def rec(i): return {"day": 100 + i, "stage": 29 + i % 3, "kid": {"per": [{"acc": (f * 7 + i) % 97 / 97, "ood": (f * 5 + 3 * i) % 89 / 89} for f in range(35)],
                    "ignorance": i / 100, "self_deception": i / 1000}, "twin": {"per": [{"acc": 0.5, "ood": 0.5} for f in range(35)], "ignorance": 9, "self_deception": 9}}
log = [rec(i) for i in range(24)]; c = SR.curve(log, list(range(29, 35)))
want = [{"day": 100 + i, "stage": 29 + i % 3, "new_acc17": [(f * 7 + i) % 97 / 97 for f in range(29, 35)],
         "old_ood10": sum((f * 5 + 3 * i) % 89 / 89 for f in range(24)) / 24, "ignorance": i / 100, "self_deception": i / 1000} for i in (0, 2, 6, 12, 23)]
curve_ok = len(c) == 5 and all(a["day"] == b["day"] and a["stage"] == b["stage"] and a["new_acc17"] == b["new_acc17"] and abs(a["old_ood10"] - b["old_ood10"]) < 1e-12
                                and a["ignorance"] == b["ignorance"] and a["self_deception"] == b["self_deception"] for a, b in zip(c, want))
def mk(o, m, s, **subj): return {"kid": {"groups": {"old": {"acc10": o}, "mm": {"acc47": m}, "self_open": s, **{k: {"over_guess47": v} for k, v in subj.items()}}}}
SR.SUBJ_CODES = {1: list(range(29, 35)), 2: list(range(35, 41))}; A = mk(.9, .5, 0., subj1=0., subj2=0.)
two = [SR.gate(A, mk(.9, .5, 0., subj1=.3, subj2=.1))["checks"], SR.gate(A, mk(.9, .5, 0., subj1=.1, subj2=.3))["checks"]]
g4 = [[v for k, v in g.items() if k.startswith("Г4")][0] for g in two]
SR.SUBJ_CODES = {}; none = [v for k, v in SR.gate(mk(.9, .5, 0.), mk(.9, .5, 0.))["checks"].items() if k.startswith("Г4")][0]
SR.SUBJ_CODES = {1: list(range(29, 35))}; SR.GATE = dict(SR.GATE, mm47_drop=.05, old10_drop=.02)
g2 = [[v for k, v in SR.gate(mk(.9, .5, 0., subj1=.3), mk(.9, m, 0., subj1=.3))["checks"].items() if k.startswith("Г2")][0] for m in (.46, .449)]
print(json.dumps({"curve": curve_ok, "g4_two": g4, "g4_none": none, "g2_own_threshold": g2}))
""", S1)
check("J0. ход дня на 24 точках (0, 2, 6, 12, 23; малыш, 10 цифр по 0–23); Г4 — по последнему предмету; без предмета Г4 не проходит; Г2 — со своим порогом",
      q == {"curve": True, "g4_two": [False, True], "g4_none": False, "g2_own_threshold": [True, False]}, q or r.stderr[-300:])

# I. правила открытия урока на границах; три открытия за 3 дня и сводка по ним
q, r = sub(r"""
import json, os, sys, shutil
sys.path.insert(0, sys.argv[1]); import noah, school_read as SR; K = noah.K; tmp, kid6 = sys.argv[2], sys.argv[3]
def prep(name, **ed):
    st = os.path.join(tmp, name); os.makedirs(st); [shutil.copy(os.path.join(kid6, f), st) for f in ("state.npz", "meta.json")]
    m = json.load(open(os.path.join(st, "meta.json"))); m.update(ed); json.dump(m, open(os.path.join(st, "meta.json"), "w")); return st
orig = K.evaluate; calls = [0]
def fake(acc, step=0.):
    def ev(net, tests):
        calls[0] += 1; return [{"acc": max(0., acc - step * calls[0]), "self": 0., "ood": 0.5} for _ in range(K.F)]
    return ev
res = {}
K.evaluate = fake(.9); st = prep("i_a", stage=27, sd=0); noah.run(1, st + "_out", st, 1e9); res["mastery_0.9"] = json.load(open(os.path.join(st, "meta.json")))["stage"]
K.evaluate = fake(.5); st = prep("i_b", stage=27, sd=14); noah.run(1, st + "_out", st, 1e9); m = json.load(open(os.path.join(st, "meta.json"))); res["sd15"] = [m["stage"], m["sd"]]
K.evaluate = fake(.99, .001); s0 = prep("i_c0", stage=26, sd=0); st = prep("i_c", stage=26, sd=0); noah.run(3, st + "_out", st, 1e9); K.evaluate = orig
log = [json.loads(x) for x in open(os.path.join(st, "log.jsonl"))]; o = SR.summary(s0, st, os.path.join(st, "log.jsonl"))
res["unlocked"] = o["unlocked"] == [[r["day"], r["unlocked"]] for r in log if "unlocked" in r] and len(o["unlocked"]) == 3
res["days"] = o["days"] == [log[0]["day"], log[-1]["day"]] and log[0]["day"] != log[-1]["day"]
res["forg"] = o["forgetting_last"] == {"kid": log[-1]["kid"]["forgetting"], "twin": log[-1]["twin"]["forgetting"]} and log[0]["kid"]["forgetting"] != log[-1]["kid"]["forgetting"]
res["grows"] = [g["day"] for g in o["grows_today"]] == [r["day"] for r in log if "grow_more" in r] and len(o["grows_today"]) == 1
print(json.dumps(res))
""", S1, tmp, KID6)
check("I. урок открывается при точности ровно 0,9 и на 15-й день (sd 0 после); три открытия за 3 дня — сводка берёт все, дни — первый и последний, забывание — последнего дня",
      q == {"mastery_0.9": 28, "sd15": [28, 0], "unlocked": True, "days": True, "forg": True, "grows": True}, q or r.stderr[-300:])

# D. жизнь с другой дозой; журнал дня в out
st = prep("d"); r = life("noah.py", 1, st, {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:20"})
ok_d = r.returncode == 0
if ok_d:
    z = np.load(os.path.join(st, "state.npz")); m = json.load(open(os.path.join(st, "meta.json"))); L = [json.loads(x) for x in open(os.path.join(st, "log.jsonl"))]
    outlog = os.path.join(st + "_out", "log.jsonl")
    ok_d = (z["kid.Wo"].shape[0] == 200 and z["twin.Wo"].shape[0] == 200 and z["kid.ema.Wo"].shape[0] == 200 and m["grows"]["29"]["k"] == 20 and m["H"] == 200
            and L[0]["grow_more"]["kid"]["H"] == 200 and os.path.exists(outlog) and open(outlog).read() == open(os.path.join(st, "log.jsonl")).read())
check("D. NOAH_GROWS=29:20: H 200 у малыша, близнеца и тени, meta H 200, запись k 20; журнал дня скопирован в out/log.jsonl", ok_d, r.stderr[-300:])

# J. сводка дня D: независимый пересчёт всех мер, групп и ворот
if ok_d:
    js = os.path.join(tmp, "sum_d.json")
    r9 = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), KID6, st, os.path.join(st, "log.jsonl"), "--json", js], cwd=ROOT,
                        env=dict(ENV, NOAH_SUBJ="1", NOAH_GROWS="29:20"), capture_output=True, text=True, timeout=1800)
    q, r = sub(r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import noah; K = noah.K
o = json.load(open(sys.argv[2])); rng = np.random.default_rng(16122026); S = []
for f in range(35):
    S.append(([K.batch(rng, [f] * 100, nd=d) for d in range(1, 8)], [K.batch(rng, [f] * 200, nd=d) for d in range(4, 8)], K.batch(rng, [f] * 300, nd=10)))
def mine(net):
    out = []
    for s17, s47, (X10, Y10) in S:
        P = [net.fwd(X)[1] for X, _ in s17]; Y = np.concatenate([y for _, y in s17]); P = np.concatenate(P)
        a17 = float((P.argmax(1) == Y).mean()); c17 = float(P.max(1).mean())
        P47 = np.concatenate([net.fwd(X)[1] for X, _ in s47]); Y47 = np.concatenate([y for _, y in s47])
        P10 = net.fwd(X10)[1]
        out.append({"acc17": a17, "self17": max(0., c17 - a17), "acc47": float((P47.argmax(1) == Y47).mean()), "guess47": float(np.bincount(Y47, minlength=10).max() / len(Y47)),
                    "acc10": float((P10.argmax(1) == Y10).mean()), "guess10": float(np.bincount(Y10, minlength=10).max() / len(Y10))})
    return out
M = lambda per, fs, k: float(np.mean([per[f][k] for f in fs]))
bad = []; gw = {}
for part, path in (("start", sys.argv[3]), ("end", sys.argv[4])):
    nets, meta = K.load(path)
    for who in ("kid", "twin"):
        per = mine(nets[who]); got = o[part][who]
        for f in range(35):
            for k in per[f]:
                if abs(per[f][k] - got["per"][f][k]) > 1e-6: bad.append((part, who, f, k, per[f][k], got["per"][f][k]))
        g = {"old": {k: M(per, range(24), k) for k in ("acc17", "acc10", "guess10", "self17")}, "mm": {k: M(per, range(24, 29), k) for k in ("acc47", "guess47", "acc10")},
             "mm_no11": M(per, range(24, 28), "acc47"), "self_open": M(per, range(meta["stage"] + 1), "self17"),
             "subj1": {**{k: M(per, range(29, 35), k) for k in ("acc17", "acc47", "guess47", "acc10", "guess10")}, "over_guess47": float(np.mean([per[f]["acc47"] - per[f]["guess47"] for f in range(29, 35)]))}}
        def walk(a, b, pre):
            for k in a:
                if isinstance(a[k], dict): walk(a[k], b[k], pre + k + ".")
                elif abs(a[k] - b[k]) > 1e-6: bad.append((part, who, pre + k, a[k], b[k]))
        walk(g, got["groups"], "")
        if who == "kid": gw[part] = g
a, b = gw["start"], gw["end"]
want = [b["old"]["acc10"] >= a["old"]["acc10"] - .02, b["mm"]["acc47"] >= a["mm"]["acc47"] - .02, b["self_open"] <= .01, b["subj1"]["over_guess47"] >= .2]
got = [v for _, v in sorted(o["gate"]["checks"].items())]
print(json.dumps({"bad": len(bad), "first": [str(x) for x in bad[:3]], "gate": want == got, "pass": o["gate"]["pass"] == all(want)}))
""", {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:20"}, js, KID6, st)
    check("J. сводка: все меры по задачам (малыш и близнец, начало и конец), группы и ворота — независимым пересчётом (зерно 16122026, длины и пороги README)",
          r9.returncode == 0 and q is not None and q["bad"] == 0 and q["gate"] and q["pass"], (q, r9.stderr[-200:], r.stderr[-200:]))
    txt_pass = "Ворота телефона: ПРОЙДЕНЫ" in r9.stdout; txt_fail = "Ворота телефона: НЕ ПРОЙДЕНЫ" in r9.stdout
    check("J2. текст сводки о воротах совпадает с json", r9.returncode == 0 and txt_pass != txt_fail and txt_pass == json.load(open(js))["gate"]["pass"])

# E. предмет 2: коды 35–40, рост на 35, сводка — Г4 и ход дня по предмету 2
s0 = prep("e0", {"stage": 34, "sd": 20}); st = prep("e", {"stage": 34, "sd": 20})
r = life("noah.py", 1, st, {"NOAH_SUBJ": "2", "NOAH_GROWS": "35:30"}); ok_e = r.returncode == 0
if ok_e:
    z = np.load(os.path.join(st, "state.npz")); m = json.load(open(os.path.join(st, "meta.json"))); L = [json.loads(x) for x in open(os.path.join(st, "log.jsonl"))]
    ok_e = (z["kid.Wz"].shape == (61, 210) and len(m["best"]["kid"]) == 41 and m["subj"] == 2 and L[0].get("unlocked") == "(a+b) mod 7"
            and sorted(m["grows"]) == ["35"] and len(L[0]["kid"]["per"]) == 41)
check("E. NOAH_SUBJ=2: 41 задача (входы 61), урок 35 «(a+b) mod 7» открыт, рост на 35 (H 210), subj 2", ok_e, r.stderr[-300:])
if ok_e:
    js = os.path.join(tmp, "sum_e.json")
    r9 = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), s0, st, os.path.join(st, "log.jsonl"), "--json", js], cwd=ROOT,
                        env=dict(ENV, NOAH_SUBJ="2", NOAH_GROWS="35:30"), capture_output=True, text=True, timeout=1800)
    o = json.load(open(js)) if r9.returncode == 0 else None
    good = o is not None and o["subj_codes"] == {"1": list(range(29, 35)), "2": list(range(35, 41))}
    if good:
        g4 = [v for k, v in o["gate"]["checks"].items() if k.startswith("Г4")][0]
        good = (g4 == (o["end"]["kid"]["groups"]["subj2"]["over_guess47"] >= .2)
                and all(c["new_acc17"] == [L[[x["day"] for x in L].index(c["day"])]["kid"]["per"][f]["acc"] for f in range(35, 41)] for c in o["curve"]))
    check("E2. сводка предмета 2: коды предметов, Г4 по предмету 2, ход дня — задачи 35–40", good, r9.stderr[-300:])
    r7 = life("noah.py", 1, st)
    check("F2. отказ: состояние с предметом 2 при NOAH_SUBJ=0 — текстом замка", r7.returncode != 0 and "училось большему числу предметов" in r7.stderr, r7.stderr[-200:])

# G. ветвь открытия урока и тень дня 5630: noah.py = kid2.py бит в бит (без NOAH_*)
a = prep("g_k", {"stage": 27, "sd": 20, "day": 5628}); b = prep("g_n", {"stage": 27, "sd": 20, "day": 5628})
r1, r2 = life("kid2.py", 3, a), life("noah.py", 3, b)
s = same_state(a, b) if r1.returncode == 0 and r2.returncode == 0 else (False, False, False)
check("G. открытие урока 28 (учитель: n, r, UCB, история, sd) и тень на дне 5630 — noah.py = kid2.py бит в бит", all(s), (s, (r1.stderr + r2.stderr)[-300:]))

# G2. вход в ступень 24 без записи grown (строка роста kid2 в копии жизни; живой мутант L30 раунда 1): noah.py = kid2.py бит в бит
def prep_nogrown(name):
    st = prep(name, {"stage": 23, "sd": 14, "day": 5628}); m = json.load(open(os.path.join(st, "meta.json"))); m.pop("grown", None)
    json.dump(m, open(os.path.join(st, "meta.json"), "w"), ensure_ascii=False, indent=1); return st
a, b = prep_nogrown("g2_k"), prep_nogrown("g2_n")
r1, r2 = life("kid2.py", 1, a), life("noah.py", 1, b)
s = same_state(a, b) if r1.returncode == 0 and r2.returncode == 0 else (False, False, False)
H2 = json.load(open(os.path.join(b, "meta.json"))).get("H") if r2.returncode == 0 else None
check("G2. вход в ступень 24 без записи grown (рост kid2, H 180 → 360): noah.py = kid2.py бит в бит", all(s) and H2 == 360, (s, H2, (r1.stderr + r2.stderr)[-300:]))

# H. в процессе: отбор памяти (KID_DAY 320, MEMN 320) и бюджет по поддельным часам — noah.run = kid2.run бит в бит
q, r = sub(r"""
import json, os, sys, shutil
sys.path.insert(0, sys.argv[1]); import kid2, noah; K = noah.K; tmp, kid6 = sys.argv[2], sys.argv[3]
assert K is kid2
def prep(name):
    st = os.path.join(tmp, name); os.makedirs(st); [shutil.copy(os.path.join(kid6, f), st) for f in ("state.npz", "meta.json")]; return st
K.MEMN = 320; a, b = prep("h_k"), prep("h_n"); K.run(3, a + "_out", a, 1e9); noah.run(3, b + "_out", b, 1e9)
class FT:
    def __init__(s): s.t = 0.
    def time(s): s.t += 1.; return s.t
K.MEMN = 20000; kid2.time = FT(); noah.time = FT(); c, d = prep("h_k2"), prep("h_n2"); K.run(10, c + "_out", c, 3.5); noah.run(10, d + "_out", d, 3.5)
print(json.dumps({"a": a, "b": b, "c": c, "d": d}))
""", {"KID_DAY": "320"}, tmp, KID6)
if q:
    s1, s2 = same_state(q["a"], q["b"]), same_state(q["c"], q["d"])
    nd = [sum(1 for _ in open(os.path.join(q[x], "log.jsonl"))) for x in ("c", "d")]
check("H. отбор памяти (KID_DAY 320, MEMN 320: 10 записей в сутки, хранится 10: равенство в 1-е сутки, отбор со 2-х) и стоп по бюджету (поддельные часы, 3,5 с → 3 дня) — noah.run = kid2.run бит в бит",
      q is not None and all(s1) and all(s2) and nd == [3, 3], (q, r.stderr[-300:]))

shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
