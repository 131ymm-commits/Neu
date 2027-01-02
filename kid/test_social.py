"""Проверки kid/social.py на заглушках (без настоящих прогонов). python3 kid/test_social.py
1. Малыш пары без речи (K = 0) — те же формулы, что kid/gru.py: ответы и градиент как у gru.GRU на тех же весах.
2. Градиент головы речи и ответа — против конечных разностей (float64).
3. Канал: talk — B на шаге t слышит символ A шага t − 1, на шаге 0 — «тишину»; cut — всегда «тишину»; shuffle — символы чужого примера
   той же пачки (сдвиг один на весь разговор); бит «кто я» — 0 у A, 1 у B; шаг «дослушать» — без цифры.
4. Клоны — один мозг: за шаг обучения один шаг Adam; у пары talk — по шагу у каждого.
5. Одиночка (solo): параметров не меньше, чем у пары talk, и меньше, чем с H + 1 больше.
6. Взаимная информация — на известных значениях. 7. cutq10: голова речи не учится; у ветвей пары есть MI и словарь речи.
8. Правка проверки (после запуска первой волны) не меняет обучения: cut10_mi и talk10 — бит в бит как в коде первой волны.
9. Правда задач — вторым способом (до повтора SOCIAL-01): ответы kid2.batch для 8 задач пересчитаны независимо из массивов цифр (от старшей):
   сравнение по модулю 9 — суммой цифр, переносы — сложением столбиком, Σ aₜ·bₜ и 2×2 — по разрядам массивов; учебные пачки и мерные наборы.
   Положительные контроли (по проверке SOCIAL-01 по трём линзам): 8 мутантов правды — каждый должен дать расхождения.
8 дополнена (там же): shuffle10 и solo, а не только cut10 и talk10."""
import os, sys
import numpy as np
os.environ.update(KID_CELL="gru", KID_LEN="7", KID_TASKS="matmul")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2, gru, social as so

ok = True
def check(good, msg):
    global ok; ok &= bool(good); print(("OK  " if good else "ПРОВАЛ ") + msg)

# 1. те же формулы, что gru.GRU
rng = np.random.default_rng(0); g = gru.GRU(rng); k = so.Kid(np.random.default_rng(1), kid2.IN, kid2.H, 0)
for key in g.p: k.p[key] = g.p[key].copy()
X, Y = kid2.batch(np.random.default_rng(2), [3, 6, 24, 25] * 4, nd=5); n = len(Y)
hs = [np.zeros((n, k.H), np.float32)]; cs = []
for t in range(X.shape[0]): h, c = k.cell(X[t], hs[-1]); hs.append(h); cs.append(c)
P = k.answer(hs[-1]); _, Pg = g.fwd(X)
check(np.abs(P - Pg).max() < 1e-6, f"ответы как у gru.GRU: max|ΔP| {np.abs(P - Pg).max():.1e}")
gk = k.backward(cs, hs, (P - so.onehot(Y, 10)) / n, [None] * len(cs)); gg, _ = g.grads(X, Y, np.ones(n, np.float32))
rel = max(float(np.abs(gk[key] - gg[key]).max() / (np.abs(gg[key]).max() + 1e-12)) for key in gg)
check(rel < 1e-5, f"градиент как у gru.GRU: наибольшее относительное расхождение {rel:.1e}")

# 2. конечные разности: L = Σ Ga·логиты ответа + Σ_t Gt·логиты речи
r = np.random.default_rng(3); IN, H, K, T, n = 7, 5, 3, 4, 6
k = so.Kid(r, IN, H, K); k.p = {key: v.astype(np.float64) for key, v in k.p.items()}
Xs = [r.normal(0, 1, (n, IN)) for _ in range(T)]; Ga = r.normal(0, 1e-3, (n, 10)); Gt = [r.normal(0, 1e-3, (n, K)) for _ in range(T)]
def loss():
    h = np.zeros((n, H)); L = 0.
    for t in range(T):
        h, _ = k.cell(Xs[t], h); L += (Gt[t] * (h @ k.p["Ws"] + k.p["bs"])).sum()
    return L + (Ga * (h @ k.p["Wo"] + k.p["bo"])).sum()
hs = [np.zeros((n, H))]; cs = []
for t in range(T): h, c = k.cell(Xs[t], hs[-1]); hs.append(h); cs.append(c)
gr = k.backward(cs, hs, Ga, list(Gt)); worst = 0.
for key in k.p:
    for idx in [tuple(r.integers(0, s) for s in k.p[key].shape) for _ in range(5)]:
        old = k.p[key][idx]; k.p[key][idx] = old + 1e-6; Lp = loss(); k.p[key][idx] = old - 1e-6; Lm = loss(); k.p[key][idx] = old
        num = (Lp - Lm) / 2e-6; worst = max(worst, abs(num - gr[key][idx]) / (abs(num) + 1e-9))
check(worst < 1e-4, f"градиент речи и ответа против конечных разностей: наибольшее относительное расхождение {worst:.1e}")

# 3. канал
K = 10; A = so.Kid(np.random.default_rng(4), so.pin(K), 8, K); B = so.Kid(np.random.default_rng(5), so.pin(K), 8, K)
a, b, ti, y = so.data(np.random.default_rng(6), 16, nd=4); T = a.shape[0]
heard = lambda o, w, t: o[w]["c"][t][0][:, so.D + so.NT: so.D + so.NT + K + 1].argmax(1)
o = so.pair_episode(A, B, a, b, ti, "talk", np.random.default_rng(7))
check(len(o["B"]["c"]) == T + 1 and len(o["A"]["s"]) == T and not o["A"]["c"][T][0][:, :so.D].any(), "шагов T + 1, речи T, на шаге «дослушать» цифры нет")
check((heard(o, "B", 0) == K).all() and all((heard(o, "B", t) == o["A"]["s"][t - 1]).all() for t in range(1, T + 1))
      and all((heard(o, "A", t) == o["B"]["s"][t - 1]).all() for t in range(1, T + 1)), "talk: на шаге t слышен символ партнёра шага t − 1, на шаге 0 — «тишина»")
check((o["A"]["c"][2][0][:, -1] == 0).all() and (o["B"]["c"][2][0][:, -1] == 1).all(), "бит «кто я»: A — 0, B — 1")
oc = so.pair_episode(A, B, a, b, ti, "cut", np.random.default_rng(7))
check(all((heard(oc, w, t) == K).all() for w in "AB" for t in range(T + 1)), "cut: всегда «тишина»")
rs = np.random.default_rng(7); sh = int(np.random.default_rng(7).integers(1, 16)); os_ = so.pair_episode(A, B, a, b, ti, "shuffle", rs)
check(all((heard(os_, "B", t) == np.roll(os_["A"]["s"][t - 1], sh)).all() for t in range(1, T + 1)) and sh != 0, f"shuffle: слышна речь чужого примера (сдвиг {sh})")

# 4. клоны и пара
for name in ("clone10", "talk10"):
    arm = so.ARMS[name]; kk = so.Kid(np.random.default_rng(8), so.pin(10), 8, 10)
    nets = {"A": kk, "B": kk} if arm.get("clone") else {"A": kk, "B": so.Kid(np.random.default_rng(9), so.pin(10), 8, 10)}
    so.train_step(arm, nets, {w: np.zeros(so.NT) for w in "AB"}, np.random.default_rng(10), np.random.default_rng(11))
    check((nets["A"].t, nets["B"].t) == (1, 1), f"{name}: шагов Adam у A и B — {nets['A'].t}, {nets['B'].t} (у клонов это один мозг)")

# 5. бюджет одиночки
pair = 2 * so.nparams(so.pin(10), so.HP, 10); hs_ = so.solo_H(10); solo = so.nparams(2 * so.D + so.NT, hs_, 0)
check(pair <= solo < so.nparams(2 * so.D + so.NT, hs_ + 1, 0), f"solo: H {hs_}, параметров {solo} при {pair} у пары talk")
# 6. взаимная информация (S8, S12): известные значения
d = np.random.default_rng(12).integers(0, 10, 20000)
mi = (so.mi_bits(d, d, 10), so.mi_bits(d % 2, d, 10), so.mi_bits(np.zeros_like(d), d, 10), so.mi_bits(np.random.default_rng(13).integers(0, 10, 20000), d, 10))
check(abs(mi[0] - np.log2(10)) < .01 and abs(mi[1] - 1) < .01 and mi[2] == 0 and mi[3] < .01, f"MI: символ = цифра {mi[0]:.3f}, чётность {mi[1]:.3f}, константа {mi[2]:.3f}, независимый {mi[3]:.4f}")

# 7. cutq10: речь не учится (голова речи не меняется), остальное учится; у ветвей пары — MI и словарь речи
arm = so.ARMS["cutq10"]; nets = {"A": so.Kid(np.random.default_rng(8), so.pin(10), 8, 10), "B": so.Kid(np.random.default_rng(9), so.pin(10), 8, 10)}
W0 = {w: {k: v.copy() for k, v in nets[w].p.items()} for w in "AB"}; base = {w: np.zeros(so.NT) for w in "AB"}
for _ in range(5): so.train_step(arm, nets, base, np.random.default_rng(10), np.random.default_rng(11))
check(all((nets[w].p[k] == W0[w][k]).all() for w in "AB" for k in ("Ws", "bs")) and all((nets[w].p["Uz"] != W0[w]["Uz"]).any() for w in "AB"),
      "cutq10: голова речи не меняется, мозг учится")
ev = so.evaluate(so.ARMS["cut10"], nets, so.tests())
n_sp = sum(T * 40 for T in range(1, so.TRAIN_D + 1)) * so.NT
check({"mi_A", "mi_B"} <= set(ev) and all(np.sum(ev["code"][w]) == n_sp for w in "AB"), f"cut10: MI и словарь речи есть; символов в словаре {n_sp} у каждого")

# 8. правка проверки не меняет обучения: cut10 нового кода = cut10 кода первой волны (коммит a6984341), бит в бит
import subprocess, importlib.util, tempfile
src = subprocess.run(["git", "show", "a6984341:kid/social.py"], capture_output=True, text=True, cwd=os.path.dirname(os.path.abspath(__file__))).stdout
if src:
    with tempfile.TemporaryDirectory() as tmp:
        open(os.path.join(tmp, "social_w1.py"), "w").write(src); sp_ = importlib.util.spec_from_file_location("social_w1", os.path.join(tmp, "social_w1.py"))
        w1 = importlib.util.module_from_spec(sp_); sp_.loader.exec_module(w1)
        a1 = w1.run("cut10", 3, 40, tmp, every=20); a2 = so.run("cut10_mi", 3, 40, tmp, every=20)
        a3 = w1.run("talk10", 3, 40, tmp, every=20); a4 = so.run("talk10", 3, 40, tmp, every=20)
        pairs = [(a1, a2), (a3, a4)] + [(w1.run(arm, 3, 40, tmp, every=20), so.run(arm, 3, 40, tmp, every=20)) for arm in ("cut10", "shuffle10", "solo")]
    same = all(x["curve"][i][k] == y_["curve"][i][k] for x, y_ in pairs for i in range(2) for k in x["curve"][i] if k != "sec")
    check(same, "cut10_mi, talk10, cut10, shuffle10 и solo нового кода совпадают с кодом первой волны (40 шагов, все поля первой волны)")
else: print("пропуск 8: нет git-истории (коммит a6984341)")
# 9. правда вторым способом
MUTS = ["цифры от младшей", "перенос без входящего", "клетка [0][1] вместо [0][0]", "первые 4 цифры вместо последних",
        "Σ со сдвигом разрядов", "b − a вместо a − b", "суммы цифр mod 10 вместо mod 9", "a ≥ b вместо a > b"]
def truth2(name, da, db, mut=None):
    """da, db — цифры одного примера от старшей (одной длины, с ведущими нулями). mut — одна механическая ошибка (положительный контроль проверки)."""
    if mut == "цифры от младшей": da, db = list(da)[::-1], list(db)[::-1]
    A = int("".join(map(str, da))); B = int("".join(map(str, db))); la, lb = list(da)[::-1], list(db)[::-1]  # la — от младшей
    if name == "(a+b) mod 10": return (la[0] + lb[0]) % 10
    if name == "(a·b) mod 10": return (la[0] * lb[0]) % 10
    if name == "(a−b) mod 10": return (B - A) % 10 if mut == "b − a вместо a − b" else (A - B) % 10
    if name == "a > b": return int(A >= B) if mut == "a ≥ b вместо a > b" else int(A > B)
    if name == "a ≡ b (mod 9)": return int(sum(da) % 10 == sum(db) % 10) if mut == "суммы цифр mod 10 вместо mod 9" else int(sum(da) % 9 == sum(db) % 9)
    if name.startswith("число переносов"):
        c = n = 0
        for x, y in zip(la, lb): c = int(x + y >= 10) if mut == "перенос без входящего" else int(x + y + c >= 10); n += c
        return min(n, 9)
    if name.startswith("строка на столбец"):
        return sum(x * y for x, y in zip(list(da)[1:], db)) % 10 if mut == "Σ со сдвигом разрядов" else sum(x * y for x, y in zip(da, db)) % 10
    if name.startswith("2×2"):
        pa, pb = ([0] * 4 + list(da))[-4:], ([0] * 4 + list(db))[-4:]  # последние 4 цифры: [[тысячи, сотни], [десятки, единицы]]
        if mut == "первые 4 цифры вместо последних": pa, pb = (list(da) + [0] * 4)[:4], (list(db) + [0] * 4)[:4]
        return (pa[0] * pb[1] + pa[1] * pb[3]) % 10 if mut == "клетка [0][1] вместо [0][0]" else (pa[0] * pb[0] + pa[1] * pb[2]) % 10
    raise ValueError(name)
r = np.random.default_rng(31); bad = tot = 0; seen = set()
sets = [so.data(r, 400) for _ in range(5)] + [x for ins, oo in so.tests() for x in ins + [oo]]
for a, b, ti, y in sets:
    for j in range(len(y)):
        nm = so.NAMES[ti[j]]; seen.add(nm); tot += 1; bad += truth2(nm, a[:, j], b[:, j]) != y[j]
check(bad == 0 and len(seen) == so.NT, f"правда 8 задач вторым способом: расхождений {bad} из {tot} (учебные пачки и мерные наборы)")
# положительные контроли: каждая механическая ошибка правды даёт расхождения с kid2 (проверка 9 их видит); «ответ + 1» убран — он расходится по арифметике
caught = {mu: sum(int(truth2(so.NAMES[ti[j]], a[:, j], b[:, j], mu) != y[j]) for a, b, ti, y in sets for j in range(len(y))) for mu in MUTS}
check(all(v > 0 for v in caught.values()), "мутанты правды пойманы (расхождений из " + f"{tot}): " + "; ".join(f"{k} — {v}" for k, v in caught.items()))
a, b, ti, y = sets[0]
other = float(np.mean([truth2(so.NAMES[ti[j]], a[:, j], b[:, j]) != truth2(so.NAMES[(ti[j] + 1) % so.NT], a[:, j], b[:, j]) for j in range(len(y))]))
check(other > .4, f"ответ соседней задачи расходится с правдой в доле {other:.2f}")
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
