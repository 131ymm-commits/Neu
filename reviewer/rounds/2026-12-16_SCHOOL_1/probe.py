"""Независимая проверка «меняет ли мутант поведение»: сравнение выходов мутанта с выходами исходного кода (коммит e044474b)
на входах, которых нет в самопроверке автора. Каждая часть — отпечаток (sha256) выходов; отличие от исходного = поведение изменено.
P1  жизнь: NOAH_SUBJ=1 NOAH_GROWS=29:30 с копии kid6, 2 дня, KID_DAY=64 — состояние, meta, журнал состояния, файлы out.
P2  предмет 2: с состояния P1 исходного кода, урок 34, sd 20 → NOAH_SUBJ=2 NOAH_GROWS=29:30,35:30, 1 день (открытие 35 и рост +30).
P3  ветвь открытия урока в копии kid2: kid6 с уроком 27 и sd 20, без NOAH_SUBJ, 2 дня (учитель, награда, UCB, sd).
P4  в процессе: K.MEMN = 64 (отбор памяти с первого дня), 3 дня; и бюджет по поддельным часам (1 с на вызов), бюджет 3,5 с.
P5  сводка: school_read исходного или мутантного кода на состояниях исходного кода — день предмета 1 (kid6 → P1) и день предмета 2
    (P2), json и текст; ворота на сетке входов с двумя предметами.
P7  длинный день: KID_DAY=640 (20 пачек днём и ночью), предмет 1, 1 день с копии kid6.
P6  правда: subjects.tasks(4) на 30 000 пар (длины 1–13, ничьи), имена, first_code, tasks(n).
python3 probe.py <папка кода> <папка заготовок> <части через запятую> > отпечатки.json"""
import hashlib, json, os, shutil, subprocess, sys
CODE, FIX, PARTS = sys.argv[1], sys.argv[2], sys.argv[3].split(",")
PY = sys.executable
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24", KID_DAY="64",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
KID6 = "/home/user/Neu/gha_out/kid6_grow/state"
WORK = os.path.join(CODE, "probe_work"); shutil.rmtree(WORK, ignore_errors=True); os.makedirs(WORK)


def h(b): return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()[:16]


def state_fp(st):
    import numpy as np
    z = np.load(os.path.join(st, "state.npz")); arr = h(b"".join(k.encode() + z[k].tobytes() + str(z[k].shape).encode() for k in sorted(z.files)))
    meta = json.load(open(os.path.join(st, "meta.json")))
    log = open(os.path.join(st, "log.jsonl")).read() if os.path.exists(os.path.join(st, "log.jsonl")) else ""
    return {"arrays": arr, "meta": h(json.dumps(meta, sort_keys=True)), "log": h(log), "log_lines": log.count("\n"), "H": int(z["kid.Wo"].shape[0]),
            "stage": meta.get("stage"), "sd": meta.get("sd")}


def life(days, st, env_add, src=None, meta_edit=None):
    os.makedirs(st, exist_ok=True)
    if src:
        for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(src, fn), st)
    if meta_edit:
        m = json.load(open(os.path.join(st, "meta.json"))); m.update(meta_edit); json.dump(m, open(os.path.join(st, "meta.json"), "w"), ensure_ascii=False, indent=1)
    r = subprocess.run([PY, "noah.py", str(days), st + "_out", st], cwd=os.path.join(CODE, "kid"), env=dict(ENV, **env_add), capture_output=True, text=True, timeout=900)
    if r.returncode != 0: return {"error": r.stderr[-300:]}
    fp = state_fp(st); fp["out_files"] = sorted(os.listdir(st + "_out")); return fp


res = {}
if "P1" in PARTS: res["P1"] = life(2, os.path.join(WORK, "p1"), {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30"}, src=KID6)
if "P2" in PARTS: res["P2"] = life(1, os.path.join(WORK, "p2"), {"NOAH_SUBJ": "2", "NOAH_GROWS": "29:30,35:30"}, src=os.path.join(FIX, "p1"), meta_edit={"stage": 34, "sd": 20})
if "P7" in PARTS:  # длинный день: 20 пачек днём и ночью (выбор снов по приоритету, отбор памяти не нужен), 1 день с копии kid6
    res["P7"] = life(1, os.path.join(WORK, "p7"), {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30", "KID_DAY": "640"}, src=KID6)
if "P3" in PARTS: res["P3"] = life(2, os.path.join(WORK, "p3"), {}, src=KID6, meta_edit={"stage": 27, "sd": 20})
if "P4" in PARTS:
    code = r"""
import json, os, shutil, sys
sys.path.insert(0, sys.argv[1]); os.chdir(sys.argv[1]); work = sys.argv[2]; kid6 = sys.argv[3]
import noah; K = noah.K
def prep(name):
    st = os.path.join(work, name); os.makedirs(st); [shutil.copy(os.path.join(kid6, f), st) for f in ("state.npz", "meta.json")]; return st
K.MEMN = 64; st = prep("p4a"); noah.run(3, st + "_out", st, 300 * 60)
class FT:
    t = 0.
    def time(s): s.t += 1.; return s.t
K.MEMN = 20000; noah.time = FT(); st2 = prep("p4b"); noah.run(10, st2 + "_out", st2, 3.5)
print(json.dumps({"a": st, "b": st2}))
"""
    r = subprocess.run([PY, "-c", code, os.path.join(CODE, "kid"), WORK, KID6], env=dict(ENV, NOAH_SUBJ="1", NOAH_GROWS="29:30"), capture_output=True, text=True, timeout=900)
    if r.returncode != 0: res["P4"] = {"error": r.stderr[-300:]}
    else:
        o = json.loads(r.stdout.strip().splitlines()[-1]); res["P4"] = {"memn64": state_fp(o["a"]), "budget_days": state_fp(o["b"])["log_lines"]}
if "P5" in PARTS:
    def summ(start, end, log, env_add):
        code = r"""
import json, sys, io, contextlib
sys.path.insert(0, sys.argv[1]); import school_read as SR
o = SR.summary(sys.argv[2], sys.argv[3], sys.argv[4]); buf = io.StringIO()
with contextlib.redirect_stdout(buf): SR.show(o)
def rnd(x):
    if isinstance(x, float): return round(x, 10)
    if isinstance(x, dict): return {k: rnd(v) for k, v in x.items()}
    if isinstance(x, list): return [rnd(v) for v in x]
    return x
print(json.dumps({"json": rnd(o), "text": buf.getvalue()}, ensure_ascii=False))
"""
        r = subprocess.run([PY, "-c", code, os.path.join(CODE, "kid"), start, end, log], env=dict(ENV, **env_add), capture_output=True, text=True, timeout=900)
        if r.returncode != 0: return {"error": r.stderr[-300:]}
        o = json.loads(r.stdout.strip().splitlines()[-1]); g = o["json"]["gate"]
        return {"json": h(json.dumps(o["json"], sort_keys=True)), "text": h(o["text"]), "gate": g["checks"], "pass": g["pass"]}
    res["P5_subj1"] = summ(KID6, os.path.join(FIX, "p1"), os.path.join(FIX, "p1", "log.jsonl"), {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30"})
    res["P5_subj2"] = summ(os.path.join(FIX, "p2_start"), os.path.join(FIX, "p2"), os.path.join(FIX, "p2", "log.jsonl"), {"NOAH_SUBJ": "2", "NOAH_GROWS": "29:30,35:30"})
    code = r"""
import json, sys, itertools
sys.path.insert(0, sys.argv[1]); import school_read as SR
SR.SUBJ_CODES = {1: list(range(29, 35)), 2: list(range(35, 41))}
def mk(o, m, s, o1, o2): return {"kid": {"groups": {"old": {"acc10": o, "acc17": o}, "mm": {"acc47": m}, "self_open": s, "subj1": {"over_guess47": o1}, "subj2": {"over_guess47": o2}}}}
A = mk(.9, .5, 0., .3, 0.)
out = [SR.gate(A, mk(o, m, s, o1, o2))["pass"] for o, m, s, o1, o2 in itertools.product((.85, .879, .88, .9), (.47, .48, .5), (.0, .01, .02), (.0, .3), (.1, .2, .25))]
print(json.dumps(out))
"""
    r = subprocess.run([PY, "-c", code, os.path.join(CODE, "kid")], env=dict(ENV, NOAH_SUBJ="2"), capture_output=True, text=True, timeout=300)
    res["P5_gate_grid"] = h(r.stdout) if r.returncode == 0 else {"error": r.stderr[-300:]}
if "P6" in PARTS:
    code = r"""
import json, sys, hashlib, numpy as np
sys.path.insert(0, sys.argv[1]); import subjects as S
r = np.random.default_rng(7); pairs = [(0, 0), (7, 0), (10 ** 12, 3), (9876543210123, 41), (1000000000001, 1000000000001)]
for _ in range(30000):
    La, Lb = int(r.integers(1, 14)), int(r.integers(1, 14)); ds = list(r.choice(10, int(r.integers(1, 4)), replace=False))
    a = int("".join(str(int(r.choice(ds))) for _ in range(La)) or 0); b = int(r.integers(0, 10 ** Lb)); pairs.append((a, b))
T = S.tasks(4); ans = [[f(a, b) for _, f in T] for a, b in pairs]
print(json.dumps({"ans": hashlib.sha256(json.dumps(ans).encode()).hexdigest()[:16], "names": [n for n, _ in T],
                  "first": [S.first_code(k) for k in (1, 2, 3, 4)], "lens": [len(S.tasks(n)) for n in range(5)]}, ensure_ascii=False))
"""
    r = subprocess.run([PY, "-c", code, os.path.join(CODE, "kid")], env=ENV, capture_output=True, text=True, timeout=300)
    res["P6"] = json.loads(r.stdout.strip().splitlines()[-1]) if r.returncode == 0 else {"error": r.stderr[-300:]}
shutil.rmtree(WORK, ignore_errors=True)
print(json.dumps(res, ensure_ascii=False, sort_keys=True))
