"""Проверки kid/social.py на заглушках (без настоящих прогонов). python3 kid/test_social.py
1. Малыш пары без речи (K = 0) — те же формулы, что kid/gru.py: ответы и градиент как у gru.GRU на тех же весах.
2. Градиент головы речи и ответа — против конечных разностей (float64).
3. Канал: talk — B на шаге t слышит символ A шага t − 1, на шаге 0 — «тишину»; cut — всегда «тишину»; shuffle — символы чужого примера
   той же пачки (сдвиг один на весь разговор); бит «кто я» — 0 у A, 1 у B; шаг «дослушать» — без цифры.
4. Клоны — один мозг: за шаг обучения один шаг Adam; у пары talk — по шагу у каждого.
5. Одиночка (solo): параметров не меньше, чем у пары talk, и меньше, чем с H + 1 больше."""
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
print("ИТОГ:", "все проверки прошли" if ok else "ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if ok else 1)
