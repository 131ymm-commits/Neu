"""CORE-05 (разведка, пилот без PREREG): GRU-малыш сам выбирает инструкцию ядра по 8 примерам «вход → ответ», без номера урока.
Слова автора 21.12.2026: «Да, делай CORE-05».
Ядро — Core5.lean: регистры, rᵢ ← (c·r[src] + use·f1·f2 + use2·f3) mod 10 (новое — третье слагаемое: «сложить два регистра»).
Библиотека — 15 регистров школы CORE-04, заданные явно (6 задержек a, b и 9 произведений aₜ₋ᵢ·bₜ₋ⱼ); CORE-04 показал, что школа их выучивает.
Вход GRU на пример: старые значения 15 регистров на последнем шаге, aₙ, bₙ и ответ (по 10 значений, one-hot) — 8 примеров подряд.
Выход: 7 голов инструкции нового регистра. Обучение — REINFORCE (награда — доля верных на 32 свежих примерах), задачи — случайные
инструкции над библиотекой, КРОМЕ тех, чьё поведение на пробах совпадает с проверочными (4 клетки 2×2, Σ aₜbₜ, aₙ + bₙ).
Проверка: жадная инструкция по 8 примерам проверочной задачи, точность на 20 цифрах. Контроли: (1) ответы примеров перемешаны
(GRU не видит связи вход → ответ); (2) случайная инструкция. Lean сверяет Python-машину (--check)."""
import json, subprocess, sys
import numpy as np
M = 10
LIB = [[0, 0, 1, 1, 0, 0, 0], [1, 1, 0, 0, 0, 0, 0], [2, 1, 0, 0, 0, 0, 0],          # r0 a, r1 a₋₁, r2 a₋₂
       [0, 0, 1, 2, 0, 0, 0], [4, 1, 0, 0, 0, 0, 0], [5, 1, 0, 0, 0, 0, 0]]          # r3 b, r4 b₋₁, r5 b₋₂
AF, BF = [1, 3, 4], [2, 6, 7]                                                     # множитель aₜ₋ᵢ: a, r0, r1; bₜ₋ⱼ: b, r3, r4 (старые)
LIB += [[0, 0, 1, AF[i], BF[j], 0, 0] for i in range(3) for j in range(3)]       # r6.. r14: aₜ₋ᵢ·bₜ₋ⱼ
K = len(LIB) + 1; NF = K + 3
HEADS = [K + 1, 3, 2, NF, NF, 2, NF]; CV = [0, 1, 10]
def to_ins(ks): return [ks[0], CV[ks[1]], ks[2], ks[3], ks[4], ks[5], ks[6]]

def run_regs(regs, A, B, upto=None):
    n, T = A.shape; R = np.zeros((n, len(regs)), np.int64)
    for t in range(T if upto is None else upto):
        F = np.column_stack([np.ones(n, np.int64), A[:, t], B[:, t], R]); new = np.empty_like(R)
        for i, (src, c, use, f1, f2, use2, f3) in enumerate(regs):
            x = R[:, src - 1] if src else 0; new[:, i] = (c * x + use * F[:, f1] * F[:, f2] + use2 * F[:, f3]) % M
        R = new
    return R

def sample(rng, n, nd):
    return tuple(np.column_stack([rng.integers(1, 10, n)] + [rng.integers(0, 10, n) for _ in range(nd - 1)]) for _ in range(2))

def answers(ins, A, B): return run_regs(LIB + [ins], A, B)[:, -1]

def mtx_cell(i, j):
    pos = lambda r, c: -4 + 2 * r + c
    return lambda A, B: (A[:, pos(i, 0)] * B[:, pos(0, j)] + A[:, pos(i, 1)] * B[:, pos(1, j)]) % 10
TESTS = [(f"2×2 [{i}][{j}]", mtx_cell(i, j)) for i in (0, 1) for j in (0, 1)] + \
        [("Σ aₜbₜ mod 10", lambda A, B: (A * B).sum(1) % 10), ("aₙ + bₙ mod 10", lambda A, B: (A[:, -1] + B[:, -1]) % 10)]
PROBE = sample(np.random.default_rng(99), 300, 6)
TEST_SIG = {tuple(f(*PROBE)) for _, f in TESTS}

def features(A, B, y):
    """Пример → вектор: one-hot старых 15 регистров, aₙ, bₙ, ответа."""
    old = run_regs(LIB, A, B, upto=A.shape[1] - 1); V = np.column_stack([old, A[:, -1], B[:, -1], y])
    X = np.zeros((len(y), V.shape[1] * 10)); X[np.arange(len(y))[:, None], np.arange(V.shape[1]) * 10 + V] = 1; return X
DIN = (len(LIB) + 3) * 10

def sig(x): return 1 / (1 + np.exp(-x))
class GRU:
    def __init__(s, rng, H=64):
        g = lambda *sh: rng.normal(0, 1 / np.sqrt(sh[0]), sh)
        s.P = {k: g(DIN, H) for k in ("Wz", "Wr", "Wn")} | {k: g(H, H) for k in ("Uz", "Ur", "Un")} | {k: np.zeros(H) for k in ("bz", "br", "bn")}
        for i, n in enumerate(HEADS): s.P[f"O{i}"] = g(H, n) * .1; s.P[f"c{i}"] = np.zeros(n)
        s.m = {k: np.zeros_like(v) for k, v in s.P.items()}; s.v = {k: np.zeros_like(v) for k, v in s.P.items()}; s.t = 0; s.H = H
    def fwd(s, X):  # X: B×T×DIN
        P = s.P; h = np.zeros((X.shape[0], s.H)); cache = []
        for t in range(X.shape[1]):
            x = X[:, t]; z = sig(x @ P["Wz"] + h @ P["Uz"] + P["bz"]); r = sig(x @ P["Wr"] + h @ P["Ur"] + P["br"])
            n = np.tanh(x @ P["Wn"] + (r * h) @ P["Un"] + P["bn"]); cache.append((x, h, z, r, n)); h = (1 - z) * n + z * h
        L = [h @ P[f"O{i}"] + P[f"c{i}"] for i in range(len(HEADS))]
        ps = [np.exp(l - l.max(1, keepdims=True)) for l in L]; ps = [p / p.sum(1, keepdims=True) for p in ps]
        return ps, h, cache
    def step(s, X, ks, adv, lr=3e-3):
        ps, h, cache = s.fwd(X); P = s.P; G = {k: np.zeros_like(v) for k, v in P.items()}; dh = np.zeros_like(h); Bn = len(adv)
        for i, (p, k) in enumerate(zip(ps, ks)):
            dl = p.copy(); dl[np.arange(Bn), k] -= 1; dl *= adv[:, None] / Bn   # градиент −adv·log p
            G[f"O{i}"] += h.T @ dl; G[f"c{i}"] += dl.sum(0); dh += dl @ P[f"O{i}"].T
        for x, hp, z, r, n in reversed(cache):
            dn = dh * (1 - z); dz = dh * (hp - n); dhp = dh * z
            dan = dn * (1 - n ** 2); daz = dz * z * (1 - z)
            G["Wn"] += x.T @ dan; G["bn"] += dan.sum(0); G["Un"] += (r * hp).T @ dan; drh = dan @ P["Un"].T
            dr = drh * hp; dhp += drh * r; dar = dr * r * (1 - r)
            G["Wz"] += x.T @ daz; G["Uz"] += hp.T @ daz; G["bz"] += daz.sum(0); dhp += daz @ P["Uz"].T
            G["Wr"] += x.T @ dar; G["Ur"] += hp.T @ dar; G["br"] += dar.sum(0); dhp += dar @ P["Ur"].T
            dh = dhp
        s.t += 1
        for k in P:
            s.m[k] = .9 * s.m[k] + .1 * G[k]; s.v[k] = .999 * s.v[k] + .001 * G[k] ** 2
            P[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)
        return G

def episode(rng, f, shuffle=False, n=8):
    nd = int(rng.integers(4, 8)); A, B = sample(rng, n, nd); y = f(A, B)
    if shuffle: y = rng.permutation(y)
    return features(A, B, y)

def train_task(rng):
    while True:
        ks = [int(rng.integers(h)) for h in HEADS]; ks[2] = int(rng.integers(2)) | (ks[5] == 0)  # хоть одно слагаемое
        ins = to_ins(ks)
        if tuple(answers(ins, *PROBE)) not in TEST_SIG: return ins

def acc(ins, f, rng, nd, n=500):
    A, B = sample(rng, n, nd); return float(np.mean(answers(ins, A, B) == f(A, B)))

def evaluate(net, rng, shuffle=False, rand=False):
    out = {}
    for name, f in TESTS:
        if rand: ins = to_ins([int(rng.integers(h)) for h in HEADS])
        else:
            ps, _, _ = net.fwd(episode(rng, f, shuffle)[None]); ins = to_ins([int(p[0].argmax()) for p in ps])
        out[name] = {"ins": [int(x) for x in ins], "20": acc(ins, f, rng, 20)}
    return out

def run(seed, updates, batch=32, shuffle=False):
    rng = np.random.default_rng(seed); net = GRU(rng); curve = []
    for u in range(updates):
        tasks = [train_task(rng) for _ in range(batch)]
        X = np.array([episode(rng, lambda A, B, t=t: answers(t, A, B), shuffle) for t in tasks]); ps, _, _ = net.fwd(X)
        ks = [np.array([rng.choice(len(p[b]), p=p[b]) for b in range(batch)]) for p in ps]; R = np.empty(batch)
        for b, t in enumerate(tasks):
            A, B = sample(rng, 32, int(rng.integers(4, 8))); R[b] = np.mean(answers(to_ins([int(k[b]) for k in ks]), A, B) == answers(t, A, B))
        net.step(X, ks, R - R.mean())
        if u % 200 == 0: curve.append(round(float(R.mean()), 3)); print(seed, "шаг", u, "награда", curve[-1], flush=True)
    return {"curve": curve, "test": evaluate(net, rng, shuffle), "random": evaluate(net, rng, rand=True)}

def gradcheck():
    rng = np.random.default_rng(0); net = GRU(rng, H=6); X = rng.random((3, 4, DIN)) < .1; X = X.astype(float)
    ks = [rng.integers(h, size=3) for h in HEADS]; adv = rng.normal(size=3)
    def loss():
        ps, _, _ = net.fwd(X); return -sum((adv * np.log(p[np.arange(3), k])).sum() for p, k in zip(ps, ks)) / 3
    m0 = {k: v.copy() for k, v in net.m.items()}; v0 = {k: v.copy() for k, v in net.v.items()}; P0 = {k: v.copy() for k, v in net.P.items()}
    G = net.step(X, ks, adv, lr=0.0); err = 0
    for k in ("Wz", "Un", "br", "O3"):
        idx = tuple(rng.integers(d) for d in P0[k].shape); e = 1e-6
        net.P[k][idx] += e; lp = loss(); net.P[k][idx] -= 2 * e; lm = loss(); net.P[k][idx] += e
        err = max(err, abs((lp - lm) / (2 * e) - G[k][idx]))
    return err

if __name__ == "__main__":
    if sys.argv[1] == "--check":
        rng = np.random.default_rng(5); L = []
        for _ in range(2000):
            regs = LIB + [to_ins([int(rng.integers(h)) for h in HEADS])]; A, B = sample(rng, 1, int(rng.integers(1, 25))); L.append((regs, A, B))
        inp = "".join(f"10 {len(r)-1} {''.join(map(str, A[0]))} {''.join(map(str, B[0]))} " + " ".join(str(x) for g in r for x in g) + "\n" for r, A, B in L)
        out = subprocess.run([sys.argv[2]], input=inp, capture_output=True, text=True).stdout.split()
        bad = sum(int(o) != int(run_regs(r, A, B)[0, -1]) for o, (r, A, B) in zip(out, L)) + abs(len(out) - len(L))
        known = {"2×2 [0][0]": [15, 1, 0, 0, 0, 1, 3 + 9], "2×2 [1][1]": [0, 0, 1, 1, 2, 1, 3 + 7],
                 "Σ aₜbₜ mod 10": [16, 1, 1, 1, 2, 0, 0], "aₙ + bₙ mod 10": [0, 0, 1, 1, 0, 1, 2]}
        kn = {n: acc(ins, dict(TESTS)[n], rng, 20, 2000) for n, ins in known.items()}; ge = gradcheck()
        print("Lean против Python: расхождений", bad, "из", len(L), "; известные инструкции, 20 цифр:", kn, "; градиент GRU, ошибка:", ge)
        print("ИТОГ: всё прошло" if bad == 0 and min(kn.values()) == 1.0 and ge < 1e-6 else "ИТОГ: ОШИБКА"); sys.exit()
    out, updates = sys.argv[1], int(sys.argv[2]); seeds = [int(x) for x in sys.argv[3].split(",")]; shuffle = len(sys.argv) > 4
    R = {}
    for sd in seeds:
        R[sd] = run(sd, updates, shuffle=shuffle)
        print(sd, {n: v["20"] for n, v in R[sd]["test"].items()}, flush=True); json.dump(R, open(out, "w"), ensure_ascii=False)
