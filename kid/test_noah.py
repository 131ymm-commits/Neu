"""Проверки школы Ноя на заглушках (kid/noah.py, kid/subjects.py). Запуск из корня: python3 kid/test_noah.py
1. Правда предметов: имена и ответы kid/subjects.py = kid/ladder.py (коды 29–50) на длинах 1–10 и краях; ответы 0–9.
2. Второй способ: ответы на числах, посчитанных вручную (литералы).
3. add_fresh при k = H — бит в бит dup.double(split="fresh"); при k = 30 — функция сохраняется, старые веса прежние,
   новые → старые и выходы новых = 0, моменты и важность новых = 0, якорь новых = их веса.
4. noah.py при NOAH_SUBJ=0 — бит в бит kid2.py: с нуля (3 дня) и с копии состояния kid6 (2 дня), KID_DAY=64.
5. NOAH_SUBJ=1, NOAH_GROWS=29:30 с копии kid6: в первый день открыт урок 29 и мозг вырос до 210 у малыша и близнеца
   (функция сохранена), входы 55; второй день идёт; продолжение с сохранённого состояния идёт.
6. Отказы: состояние с предметом при NOAH_SUBJ=0; рост не на ступени школы."""
import json, os, shutil, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
os.environ.setdefault("KID_TASKS", "matmul")
ok = True
def check(name, cond, extra=""):
    global ok; ok &= bool(cond); print(("OK  " if cond else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""), flush=True)

import subjects, ladder, kid2, dup
# 1. правда предметов = kid/ladder.py
ST = subjects.tasks(4); r = np.random.default_rng(20261216); bad = []; outr = []
check("1а. 22 задачи, коды 29–50, имена как в kid/ladder.py", len(ST) == 22 and [n for n, _ in ST] == ladder.TASK_NAMES[29:51])
for c, (nm, f) in enumerate(ST, 29):
    pairs = [(0, 0), (0, 7), (7, 0), (10 ** 9, 1), (9999999999, 9999999999), (1000000007, 12)]
    for T in range(1, 11):
        a = r.integers(10 ** (T - 1) if T > 1 else 0, 10 ** T, 300); b = r.integers(0, 10 ** r.integers(1, 11), 300)
        pairs += list(zip(a.tolist(), b.tolist()))
    for a, b in pairs:
        y = f(a, b)
        if y != ladder.TASK[c](a, b): bad.append((c, a, b))
        if not 0 <= y <= 9: outr.append((c, a, b, y))
check("1б. ответы = kid/ladder.py на длинах 1–10 и краях", not bad, f"расхождений {len(bad)}")
check("1в. ответы в 0–9", not outr, f"вне диапазона {len(outr)}")
check("1г. первые коды предметов 29, 35, 41, 46", [subjects.first_code(k) for k in (1, 2, 3, 4)] == [29, 35, 41, 46])

# 2. второй способ: литералы, посчитанные вручную
F = {nm: f for nm, f in ST}
lit = [("место наибольшей цифры a", 5190, 0, 1),           # цифры от младшей 0, 9, 1, 5 — девятка на месте 1
       ("место наибольшей цифры a", 7, 3, 0), ("место наибольшей цифры a", 9090, 0, 1),  # первая из равных от младшей
       ("сколько разрядов, где цифра a больше цифры b", 5190, 4321, 2),  # 0>1 нет, 9>2 да, 1>3 нет, 5>4 да
       ("сколько разрядов, где цифра a больше цифры b", 5, 123, 1),       # 5>3 да, 0>2 нет, 0>1 нет
       ("число различных цифр a", 1123, 0, 3), ("число различных цифр a", 1234567890, 0, 9),  # 10 различных — до 9
       ("цифра a в разряде (b mod 7)", 98765, 9, 7),        # 9 mod 7 = 2; разряд 2 числа 98765 — 7
       ("цифра a в разряде (b mod 7)", 12, 13, 0),          # 13 mod 7 = 6; у 12 такого разряда нет — 0
       ("самая частая цифра a", 1223334, 0, 3), ("самая частая цифра a", 1122, 0, 1), ("самая частая цифра a", 908, 0, 0),
       ("место наименьшей цифры a", 5190, 0, 0), ("место наименьшей цифры a", 3519, 0, 1),  # цифры от младшей 9, 1, 5, 3 — единица на месте 1
       ("(a+b) mod 7", 12, 9, 0), ("(a·b) mod 9", 12, 15, 0), ("(a·b) mod 9", 7, 8, 2), ("|a−b| mod 10", 3, 18, 5),
       ("(a+2b) mod 10", 7, 9, 5), ("a mod 6", 47, 0, 5), ("(a+b) mod 4", 7, 6, 1),
       ("(A+B)[0][0] mod 10", 1234, 5678, 6), ("(A+B)[0][1] mod 10", 1234, 5678, 8), ("(A+B)[1][0] mod 10", 1234, 5678, 0),
       ("(A+B)[1][1] mod 10", 1234, 5678, 2), ("(A+B)[0][0] mod 10", 34, 5678, 5),   # у 34 верхняя строка 0, 0
       ("след A·B mod 10", 1234, 5678, 9),  # A = [[1,2],[3,4]], B = [[5,6],[7,8]]: (A·B)[0][0] = 19, [1][1] = 50; 19 + 50 = 69
       ("число цифр a", 1234567890, 0, 9), ("число цифр a", 0, 0, 1), ("число нулей a", 1002003, 0, 4), ("число нулей a", 0, 0, 1),
       ("число чётных цифр a", 2468135, 0, 4), ("число совпадений цифр a и b по разрядам", 1234, 1294, 3),
       ("число совпадений цифр a и b по разрядам", 7, 1007, 3),  # разряды 0–3: 7=7, 0=0, 0=0, 0≠1
       ("число цифр a больше 4", 5160972, 0, 4)]
badl = [(nm, a, b, F[nm](a, b), y) for nm, a, b, y in lit if F[nm](a, b) != y]
check("2. литералы, посчитанные вручную (35 примеров, все 22 задачи)", not badl and len({nm for nm, *_ in lit}) == 22, f"{badl[:3]}")

# 3. add_fresh
import noah
from gru import GRU
def stub(seed, H=90, IN=49):
    kid2.H = H; kid2.IN = IN; rr = np.random.default_rng(seed); n = GRU(rr)
    for k in ("bz", "br", "bn", "bo"): n.p[k] = rr.normal(0, .5, n.p[k].shape).astype(np.float32)
    n.fisher = {k: np.abs(rr.normal(0, 1, v.shape)).astype(np.float32) for k, v in n.p.items()}; n.anchor = {k: v.copy() for k, v in n.p.items()}
    n.m = {k: rr.normal(0, 1e-3, v.shape).astype(np.float32) for k, v in n.p.items()}; n.v = {k: np.abs(rr.normal(0, 1e-6, v.shape)).astype(np.float32) for k, v in n.p.items()}
    return n
def data(seed, IN=49, T=7, n=64):
    rr = np.random.default_rng(seed); X = np.zeros((T, n, IN), np.float32)
    for t in range(T): X[t, np.arange(n), rr.integers(0, 10, n)] = 1; X[t, np.arange(n), 10 + rr.integers(0, 10, n)] = 1
    X[:, np.arange(n), 20 + rr.integers(0, IN - 20, n)] = 1
    return X
a, b = stub(1), stub(1); dup.double(a, np.random.default_rng(3), "fresh"); noah.add_fresh(b, np.random.default_rng(3), 90)
same = all(np.array_equal(getattr(a, at)[k], getattr(b, at)[k]) and getattr(a, at)[k].dtype == getattr(b, at)[k].dtype
           for at in ("p", "m", "v", "fisher", "anchor") for k in a.p)
check("3а. add_fresh(k = H) — бит в бит dup.double(fresh): веса, моменты, важность, якорь", same)
n = stub(2); X = data(4); kid2.H = 90; P0 = n.fwd(X)[1]; old = {at: {k: v.copy() for k, v in getattr(n, at).items()} for at in ("p", "m", "v", "fisher", "anchor")}
Hn = noah.add_fresh(n, np.random.default_rng(5), 30); kid2.H = Hn; d = float(np.abs(n.fwd(X)[1] - P0).max())
check("3б. k = 30: H 120, функция сохраняется", Hn == 120 and n.p["Wo"].shape == (120, 10) and n.p["Uz"].shape == (120, 120) and d < 1e-5, f"max|ΔP| {d:.1e}")
keep = all(np.array_equal(getattr(n, at)[k][:90, :90] if k in dup.U_K else (getattr(n, at)[k][:, :90] if k in dup.IN_K else getattr(n, at)[k][:90]), old[at][k])
           for at in old for k in n.p if k != "bo") and all(np.array_equal(getattr(n, at)["bo"], old[at]["bo"]) for at in old)
check("3в. старые веса, моменты, важность и якорь — прежние", keep)
zero = all(not getattr(n, at)[k][90:, :90].any() for at in ("p", "m", "v", "fisher", "anchor") for k in dup.U_K) and not n.p["Wo"][90:].any() \
    and all(not getattr(n, at)[k][..., 90:].any() for at in ("m", "v", "fisher") for k in dup.IN_K + dup.U_K + dup.B_K) and not n.p["bz"][90:].any()
check("3г. новые → старые и выходы новых = 0; моменты и важность новых = 0; смещения новых = 0", zero)
check("3д. якорь новых = их веса; входы новых случайные", all(np.array_equal(n.anchor[k][..., 90:], n.p[k][..., 90:]) for k in dup.IN_K + dup.U_K)
      and float(n.p["Wz"][:, 90:].std()) > .05 and float(n.p["Uz"][:, 90:].std()) > .02)

# 4–6. жизнь: noah.py против kid2.py (подпроцессы, окружение роста kid6)
ENV = dict(os.environ, KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           KID_DAY="64", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")
for k in ("NOAH_SUBJ", "NOAH_GROWS"): ENV.pop(k, None)
KID6 = os.path.join(ROOT, "gha_out", "kid6_grow", "state")
tmp = tempfile.mkdtemp(prefix="noah_")
def life(prog, days, st, env_add=None, src=None):
    os.makedirs(st, exist_ok=True)
    if src and not os.path.exists(os.path.join(st, "state.npz")):
        for fn in ("state.npz", "meta.json"): shutil.copy(os.path.join(src, fn), st)
    e = dict(ENV, **(env_add or {}))
    return subprocess.run([sys.executable, prog, str(days), st + "_out", st], cwd=HERE, env=e, capture_output=True, text=True, timeout=1800)
def same_state(s1, s2):
    z1, z2 = np.load(os.path.join(s1, "state.npz")), np.load(os.path.join(s2, "state.npz"))
    arr = sorted(z1.files) == sorted(z2.files) and all(np.array_equal(z1[k], z2[k]) for k in z1.files)
    m1, m2 = open(os.path.join(s1, "meta.json")).read(), open(os.path.join(s2, "meta.json")).read()
    l1, l2 = open(os.path.join(s1, "log.jsonl")).read(), open(os.path.join(s2, "log.jsonl")).read()
    return arr, m1 == m2, l1 == l2 and len(l1) > 0
r1 = life("kid2.py", 3, os.path.join(tmp, "k_new")); r2 = life("noah.py", 3, os.path.join(tmp, "n_new"))
check("4а. с нуля, 3 дня: оба прогона без ошибки", r1.returncode == 0 and r2.returncode == 0, (r1.stderr + r2.stderr)[-300:])
if r1.returncode == 0 and r2.returncode == 0:
    s = same_state(os.path.join(tmp, "k_new"), os.path.join(tmp, "n_new"))
    check("4б. с нуля: состояние, meta и журнал noah.py = kid2.py бит в бит", all(s), f"веса {s[0]}, meta {s[1]}, журнал {s[2]}")
r1 = life("kid2.py", 2, os.path.join(tmp, "k_6"), src=KID6); r2 = life("noah.py", 2, os.path.join(tmp, "n_6"), src=KID6)
check("4в. с копии kid6, 2 дня: оба прогона без ошибки", r1.returncode == 0 and r2.returncode == 0, (r1.stderr + r2.stderr)[-300:])
if r1.returncode == 0 and r2.returncode == 0:
    s = same_state(os.path.join(tmp, "k_6"), os.path.join(tmp, "n_6"))
    check("4г. с копии kid6: состояние, meta и журнал noah.py = kid2.py бит в бит", all(s), f"веса {s[0]}, meta {s[1]}, журнал {s[2]}")

S1 = {"NOAH_SUBJ": "1", "NOAH_GROWS": "29:30"}; st5 = os.path.join(tmp, "n_s1")
r5 = life("noah.py", 2, st5, S1, src=KID6)
check("5а. предмет 1 с ростом: 2 дня без ошибки", r5.returncode == 0, r5.stderr[-400:])
if r5.returncode == 0:
    L = [json.loads(x) for x in open(os.path.join(st5, "log.jsonl"))]; meta = json.load(open(os.path.join(st5, "meta.json"))); z = np.load(os.path.join(st5, "state.npz"))
    g = L[0].get("grow_more", {})
    check("5б. в первый день открыт урок 29 «место наибольшей цифры a»", L[0].get("unlocked") == "место наибольшей цифры a" and L[1]["stage"] == 29, f"{L[0].get('unlocked')}")
    check("5в. рост +30: малыш и близнец H 210, функция сохранена (max|ΔP| < 1e-5)",
          g.get("kid", {}).get("H") == 210 and g.get("twin", {}).get("H") == 210 and max(g["kid"]["maxdP"], g["twin"]["maxdP"]) < 1e-5, f"{g}")
    check("5г. состояние: входы 55, H 210 у малыша, близнеца и тени; best на 35 задач; grows['29']; subj 1",
          z["kid.Wz"].shape == (55, 210) and z["twin.Uz"].shape == (210, 210) and z["kid.ema.Wo"].shape == (210, 10) and z["kid.m.Wz"].shape == (55, 210)
          and len(meta["best"]["kid"]) == 35 and meta["grows"]["29"]["k"] == 30 and meta["subj"] == 1 and meta["stage"] == 29, f"{z['kid.Wz'].shape}")
    check("5д. второй день — ступень 29, проверка 35 задач", len(L) == 2 and L[1]["stage"] == 29 and len(L[1]["kid"]["per"]) == 35)
    r6 = life("noah.py", 1, st5, S1)
    L2 = [json.loads(x) for x in open(os.path.join(st5, "log.jsonl"))]
    check("5е. продолжение с сохранённого состояния (H 210) идёт, второго роста нет", r6.returncode == 0 and len(L2) == 3 and "grow_more" not in L2[2]
          and np.load(os.path.join(st5, "state.npz"))["kid.Wo"].shape == (210, 10), r6.stderr[-300:])
    r7 = life("noah.py", 1, st5)
    check("6а. отказ: состояние с предметом при NOAH_SUBJ=0", r7.returncode != 0 and ("предмет" in r7.stderr or "Error" in r7.stderr), r7.stderr[-200:])
r8 = life("noah.py", 1, os.path.join(tmp, "n_bad"), {"NOAH_SUBJ": "1", "NOAH_GROWS": "24:30"}, src=KID6)
check("6б. отказ: рост не на ступени школы (24)", r8.returncode != 0 and "рост" in r8.stderr, r8.stderr[-200:])
# 7. сводка учебного дня (kid/school_read.py) на заглушке и ворота телефона на границах
if r5.returncode == 0:
    js = os.path.join(tmp, "sum.json")
    r9 = subprocess.run([sys.executable, os.path.join(HERE, "school_read.py"), KID6, st5, os.path.join(st5, "log.jsonl"), "--json", js], cwd=ROOT,
                        env=dict(ENV, **S1), capture_output=True, text=True, timeout=1800)
    check("7а. сводка дня идёт на заглушке", r9.returncode == 0 and os.path.exists(js), r9.stderr[-400:])
    if r9.returncode == 0:
        o = json.load(open(js)); g1 = o["end"]["kid"]["groups"]
        check("7б. сводка: начало H 180 и 29 уроков, конец H 210 и урок 29; рост сегодня один; урок 29 открыт; 35 задач",
              o["start"]["H"] == 180 and o["start"]["stage"] == 28 and o["end"]["H"] == 210 and o["end"]["stage"] == 29 and len(o["grows_today"]) == 1
              and o["unlocked"][0][1] == "место наибольшей цифры a" and len(o["names"]) == 35 and len(o["end"]["kid"]["per"]) == 35
              and o["subj_codes"] == {"1": [29, 30, 31, 32, 33, 34]} and "subj1" in g1 and len(o["curve"]) >= 2)
        p29 = o["end"]["kid"]["per"][29]
        check("7в. угадывание и точности в [0, 1]; у «места наибольшей цифры» на 10 цифрах ответы 0–9", all(0 <= p[k] <= 1 for p in o["end"]["kid"]["per"] for k in p)
              and 0 < p29["guess10"] < 1)
        # второй способ для одной задачи и ворота на границах — в подпроцессе с окружением дня (kid2 читает KID_* при импорте)
        code = r"""
import json, sys, numpy as np
sys.path.insert(0, sys.argv[1]); import school_read as SR
S = SR.sets(); X10, Y10 = S[29][2]; nets, _ = SR.K.load(sys.argv[2]); n = nets["kid"]
one = float(np.mean([int(n.fwd(X10[:, i:i + 1])[1].argmax(1)[0] == Y10[i]) for i in range(len(Y10))]))
maj = float(np.bincount(Y10, minlength=10).max() / len(Y10))
SR.SUBJ_CODES = {1: list(range(29, 35))}
def mk(old10, mm47, self_open, over):
    return {"kid": {"groups": {"old": {"acc10": old10}, "mm": {"acc47": mm47}, "self_open": self_open, "subj1": {"over_guess47": over}}}}
A = mk(.90, .50, 0., 0.)
cases = [(mk(.88, .48, .01, .2), True), (mk(.8799, .48, .01, .2), False), (mk(.88, .4799, .01, .2), False),
         (mk(.88, .48, .0101, .2), False), (mk(.88, .48, .01, .1999), False), (mk(.95, .6, 0., .9), True)]
print(json.dumps({"one": one, "maj": maj, "gate": [SR.gate(A, B)["pass"] == w for B, w in cases]}))
"""
        r10 = subprocess.run([sys.executable, "-c", code, HERE, st5], cwd=ROOT, env=dict(ENV, **S1), capture_output=True, text=True, timeout=1800)
        q = json.loads(r10.stdout.strip().splitlines()[-1]) if r10.returncode == 0 else {}
        check("7г. точность на 10 цифрах (задача 29) по одному примеру = сводке", r10.returncode == 0 and abs(q["one"] - p29["acc10"]) < 1e-12,
              f"{q.get('one')} против {p29['acc10']}; {r10.stderr[-200:]}")
        check("7д. угадывание (задача 29, 10 цифр) = доля самого частого ответа", bool(q) and abs(q["maj"] - p29["guess10"]) < 1e-12)
        check("7е. ворота Г1–Г4 на границах (−0,02 проходит, −0,0201 нет; самообман 0,01 проходит; 0,2 над угадыванием проходит)",
              bool(q) and all(q["gate"]), f"{q.get('gate')}")
shutil.rmtree(tmp, ignore_errors=True)
print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ")
sys.exit(0 if ok else 1)
