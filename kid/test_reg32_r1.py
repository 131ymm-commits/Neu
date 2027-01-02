"""REG32-01 р1, проверяющий (копия из reviewer/rounds/2026-12-16_REG32-01_1, путь к корню — от kid/): патч самопроверки kid/reg32.py — проверки, которых нет в --selftest автора.
python3 test_reg32_r1.py [<корень с kid/>]   (по умолчанию — корень репозитория; раннер мутантов даёт копию)
Ожидаемые значения — литералы README §3, §5 и kid/probe32.py, а не константы модуля (урок SOCIAL-01 р2 № 1).
Счёт: H 12 и 40 шагов в run(); main() — H 210 и 20 шагов (две жизни) — проверка кода, не обучение."""
import json, os, subprocess, sys, tempfile
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32, kid2
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
ok = []
def chk(name, cond): ok.append((name, bool(cond)))

# A. константы плана — литералы README §3
chk("A1 ветви и головы: base, base2, base3, think, thinkpre, endmark — без голов; reg, regshuf, reg1, regshuf1 — головы a; regb, regb1 — a и b (README §3 после р1)",
    reg32.ARMS == {"base": "", "reg": "a", "regshuf": "a", "regb": "ab", "base2": "", "think": "", "thinkpre": "", "endmark": "",
                   "base3": "", "reg1": "a", "regshuf1": "a", "regb1": "ab"})
chk("A2 длины обучения 1–7, пачка 32", (reg32.TRAIN_D, reg32.B) == (7, 32))
chk("A3 мерные длины 1–7, 10, 13; кривая — 5, 7, 10", reg32.LENS == (1, 2, 3, 4, 5, 6, 7, 10, 13) and reg32.CURVE == (5, 7, 10))
chk("A4 по 1000 чисел на длину; пробник 4000 + 2000", (reg32.NTEST, reg32.NPROBE) == (1000, 6000))
src32 = open(os.path.join(ROOT, "kid", "probe32.py")).read()
chk("A5 λ пробника = 1,0 и = LAM в kid/probe32.py", reg32.LAM == 1.0 and "\nLAM = 1.0\n" in src32)

# B. мерные наборы и пробник — независимый пересчёт (зерна 3240 и 3241, ровно L цифр, правда по формуле)
def enc(a, b, T):
    X = np.zeros((T, len(a), 20), np.float32)
    for t in range(T):  # шаг t — цифра при 10^(T−1−t): от старшей
        X[t, np.arange(len(a)), (a // 10 ** (T - 1 - t)) % 10] = 1; X[t, np.arange(len(a)), 10 + (b // 10 ** (T - 1 - t)) % 10] = 1
    return X
r = np.random.default_rng(3240); TS = reg32.tests(); good = True
for L in (1, 2, 3, 4, 5, 6, 7, 10, 13):
    a = r.integers(10 ** (L - 1), 10 ** L, 1000); b = r.integers(10 ** (L - 1), 10 ** L, 1000)
    X, Y, a_, b_ = TS[L]
    good &= np.array_equal(a, a_) and np.array_equal(b, b_) and np.array_equal(X, enc(a, b, L)) and np.array_equal(Y, (a // 10 ** (b % 7)) % 10)
chk("B1 мерные наборы: зерно 3240, по 1000 чисел ровно L цифр (L = 1–7, 10, 13), вход от старшей, правда (a // 10^(b mod 7)) mod 10", good)
r = np.random.default_rng(3241); a = r.integers(10 ** 6, 10 ** 7, 6000); b = r.integers(10 ** 6, 10 ** 7, 6000); PS = reg32.probe_set()
chk("B2 набор пробника: зерно 3241, 6000 чисел ровно 7 цифр", np.array_equal(PS[1], a) and np.array_equal(PS[2], b) and np.array_equal(PS[0], enc(a, b, 7)))

# C. пробник: ключ a{k} — разряд k от младшей; проверка — на строках 4000–5999
class OneDigit:  # h_T — one-hot младшей цифры a (и шум); пробник должен читать a0 и не читать a6
    def __init__(s, k, test_noise=False): s.k, s.tn = k, test_noise
    def fwd(s, X):
        T = X.shape[0]; a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** (T - 1 - t) for t in range(T))
        h = np.concatenate([np.eye(10)[(a // 10 ** s.k) % 10], np.random.default_rng(1).normal(0, .1, (len(a), 5))], 1)
        if s.tn: h[4000:] = np.random.default_rng(2).normal(0, 1, h[4000:].shape)  # проверочная часть — шум
        return ([], h), None
p0 = reg32.probe(OneDigit(0), PS); p6 = reg32.probe(OneDigit(6), PS); pn = reg32.probe(OneDigit(0, True), PS)
chk("C1 пробник: a0 — младшая цифра (регистр младшей → a0 ≥ 0,95, a6 ≤ 0,2; регистр старшей → a6 ≥ 0,95, a0 ≤ 0,2)",
    p0["a0"]["acc"] >= .95 and p0["a6"]["acc"] <= .2 and p6["a6"]["acc"] >= .95 and p6["a0"]["acc"] <= .2)
chk("C2 пробник проверяется на строках 4000–5999 (там шум → a0 ≤ 0,2)", pn["a0"]["acc"] <= .2)

# D. run(): шаг обучения, пачка, длины, ведущие нули, кривая каждые 5 %, точность голов — на длине 7
rec = []; _step = kid2.RNN.step
def spy(s, X, Y, w, lr, ewc=0.):
    rec.append((lr, X.shape, X.copy())); return _step(s, X, Y, w, lr, ewc)
kid2.RNN.step = spy
out = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); R = {}
try:
    for arm in ("base", "reg", "regshuf", "regb", "think"):
        rec.clear(); R[arm] = reg32.run((arm, 7, 40, .3, 12, out)); R[arm]["_rec"] = list(rec)
finally:
    kid2.RNN.step = _step
lrs = [x[0] for x in R["base"]["_rec"]]
chk("D1 шаг 1e-3 до 70 % шагов (28 из 40), затем 3e-4", len(lrs) == 40 and all(v == 1e-3 for v in lrs[:28]) and all(v == 3e-4 for v in lrs[28:]))
shp = [x[1] for x in R["base"]["_rec"]]
chk("D2 пачка 32 примера, длины 1–7 (base)", all(s_[1] == 32 and 1 <= s_[0] <= 7 for s_ in shp) and {s_[0] for s_ in shp} == set(range(1, 8)))
lead = [x[2] for x in R["base"]["_rec"] if x[1][0] >= 2]
chk("D3 обучение с ведущими нулями: у части чисел a старшая цифра 0 (числа от 0 до 10^T − 1)", any((X[0, :, 0] == 1).any() for X in lead))
chk("D4 think: в обучении на шаг больше цифр, последний шаг — нулевой", all(x[1][0] >= 2 and not x[2][-1].any() for x in R["think"]["_rec"]))
chk("D5 кривая — 20 точек, каждые 5 % шагов (2, 4, …, 40)", [c["step"] for c in R["base"]["curve"]] == list(range(2, 41, 2)))
nets = reg32._LAST; T7 = reg32.tests()[7]
chk("D6 точность голов в json — на мерном наборе длины 7 (пересчёт сетью из run)",
    all(R[a_]["heads"] == nets[(a_, 7)].head_acc(T7[0], T7[2], T7[3]) for a_ in ("reg", "regshuf", "regb")))
chk("D7 головы: reg и regshuf — a0…a6, regb — a0…a6 и bmod7", sorted(R["reg"]["heads"]) == sorted(R["regshuf"]["heads"]) == [f"a{k}" for k in range(7)]
    and sorted(R["regb"]["heads"]) == sorted([f"a{k}" for k in range(7)] + ["bmod7"]))

# E. main(): задания пилота зовут его без --lam и --H — значения по умолчанию из README (λ 0,3, H 210) и все сиды диапазона
o2 = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
pr = subprocess.run([sys.executable, os.path.join(ROOT, "kid", "reg32.py"), o2, "--arm", "reg", "--seeds", "5-6", "--steps", "20"], capture_output=True, text=True, timeout=120)
js = {s: json.load(open(os.path.join(o2, f"reg_s{s}.json"))) for s in (5, 6) if os.path.exists(os.path.join(o2, f"reg_s{s}.json"))}
chk("E1 main: --seeds 5-6 → жизни сидов 5 и 6; λ по умолчанию 0,3; H по умолчанию 210", pr.returncode == 0 and sorted(js) == [5, 6]
    and all(j["lam"] == .3 and j["H"] == 210 and j["steps"] == 20 for j in js.values()))

# E2. λ из аргумента доходит до голов (задание с другим λ — предложение р1, № 5) и до json; итог и угадывание — на всех длинах README
out3 = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); r1 = reg32.run(("reg", 8, 20, 1.0, 12, out3))
chk("E2 run(λ = 1,0): головы сети учатся с λ 1,0, в json — 1,0", reg32._LAST[("reg", 8)].lam == 1.0 and r1["lam"] == 1.0)
o4 = tempfile.mkdtemp(dir=os.environ.get("TMPDIR"))
pr4 = subprocess.run([sys.executable, os.path.join(ROOT, "kid", "reg32.py"), o4, "--arm", "reg", "--seeds", "5-5", "--steps", "10", "--lam", "1", "--H", "12"], capture_output=True, text=True, timeout=120)
j4 = json.load(open(os.path.join(o4, "reg_s5.json"))) if os.path.exists(os.path.join(o4, "reg_s5.json")) else {}
chk("E3 main: --lam 1 --H 12 доходят до жизни (json: λ 1,0, H 12)", pr4.returncode == 0 and j4.get("lam") == 1.0 and j4.get("H") == 12)
LK = {f"acc{L}" for L in (1, 2, 3, 4, 5, 6, 7, 10, 13)}
chk("E4 итог и угадывание в json — на всех длинах README (1–7, 10, 13)", all(set(R[a_]["final"]) == LK and set(R[a_]["guess"]) == {k.replace("acc", "guess") for k in LK} for a_ in R))

# F. положительный контроль меры: построенная GRU (construct_gru.py, H 210, без пустого шага) решает задачу — точность 1,0 на всех длинах
import construct_gru
reg32.setup(210); from gru import GRU
net = GRU(np.random.default_rng(0)); net.p = construct_gru.build(); TS = reg32.tests()
chk("F1 положительный контроль: построенная GRU даёт точность 1,0 на всех мерных длинах (reg32.acc, reg32.tests)",
    all(reg32.acc(net, TS[L][0], TS[L][1]) == 1.0 for L in reg32.LENS))
neg = GRU(np.random.default_rng(0)); neg.p = construct_gru.build(); neg.p["Un"][67:127, :] = 0  # без регистра: разряды 1–6 не доходят до ответа
chk("F2 отрицательный контроль: та же сеть без регистра — длина 7 ≤ 0,3 (ответ верен лишь при b mod 7 = 0 и по угадыванию)", reg32.acc(neg, TS[7][0], TS[7][1]) <= .3)

for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
