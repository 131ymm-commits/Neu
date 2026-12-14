"""Ной-малыш, мир 2: числа по десятичным цифрам (от младшей), рекуррентная сеть с общими весами по разрядам.
Обучение — числа до 3 цифр; вне диапазона — 5-значные (те же веса, больше шагов). Разработка, не опыт с вердиктом (PREREG нет).
Малыш: дофамин (ошибка ожидания), боль (уверенная ошибка), любопытство, усталость, настроение; сны — больше удач
(решение автора 12.12.2026: «постоянные ошибки — ежедневный кошмар»), ошибки реже; закрепление EWC.
Близнец — контроль на том же бюджете: без модуляции и снов, ночью — свежие примеры текущего урока.
python3 kid/kid2.py <дней> <out> <state> [бюджет_с]"""
import json, os, shutil, sys, time
import numpy as np

def isprime(a): return int(a > 1 and all(a % d for d in range(2, int(a ** .5) + 1)))
def dsum(a): return sum(map(int, str(a)))
def carries(a, b):
    c = n = 0
    while a or b: c = (a % 10 + b % 10 + c) // 10; n += c; a //= 10; b //= 10
    return min(n, 9)
FAM = [("чётность a", lambda a, b: a % 2), ("a > b", lambda a, b: int(a > b)), ("a mod 3", lambda a, b: a % 3),
       ("(a+b) mod 10", lambda a, b: (a + b) % 10), ("сумма цифр a mod 10", lambda a, b: dsum(a) % 10),
       ("a mod 9", lambda a, b: a % 9), ("(a·b) mod 10", lambda a, b: (a * b) % 10), ("a простое", lambda a, b: isprime(a)),
       # ступень 2 (слова автора 12.12.2026: «Он уже всему научился. Учи его дальше»)
       ("(a−b) mod 10", lambda a, b: (a - b) % 10), ("a mod 4", lambda a, b: a % 4), ("наибольшая цифра a", lambda a, b: max(map(int, str(a)))),
       ("сколько семёрок в a, до 9", lambda a, b: min(9, str(a).count("7"))), ("a mod 11", lambda a, b: a % 11 if a % 11 < 10 else 9),
       ("a делится на b", lambda a, b: int(b > 0 and a % b == 0)), ("НОД(a,b) = 1", lambda a, b: int(__import__("math").gcd(a, b) == 1)),
       ("a + b ≥ 10^длины", lambda a, b: int(a + b >= 10 ** max(len(str(a)), len(str(b))))),
       # ступень 3 (слова автора 12.12.2026: «учи. и учись учить. и анализируй»)
       ("a mod 7", lambda a, b: a % 7), ("(a+b) mod 9", lambda a, b: (a + b) % 9), ("a mod 8", lambda a, b: a % 8),
       ("a — палиндром", lambda a, b: int(str(a) == str(a)[::-1])), ("цифры a не убывают", lambda a, b: int(list(str(a)) == sorted(str(a)))),
       ("последняя ненулевая цифра a", lambda a, b: int(str(a).rstrip("0")[-1]) if a else 0),
       ("a ≡ b (mod 9)", lambda a, b: int(a % 9 == b % 9)), ("число переносов в a+b, до 9", lambda a, b: carries(a, b))]
TASKS = os.environ.get("KID_TASKS", "")  # matmul — ступень 4: умножение матриц (MATMUL-2); по умолчанию 24 задачи, как раньше
assert TASKS in ("", "matmul")
def mtx(x): return [[x // 1000 % 10, x // 100 % 10], [x // 10 % 10, x % 10]]  # 2×2 из последних 4 цифр: «1234» -> [[1, 2], [3, 4]]
def mmcell(a, b, i, j): A, Bm = mtx(a), mtx(b); return (A[i][0] * Bm[0][j] + A[i][1] * Bm[1][j]) % 10
def dotd(a, b):  # строка на столбец: Σ по разрядам aₜ·bₜ mod 10 (разряды выровнены по месту, как в kid/matmul.py, dot)
    s = 0
    while a or b: s += (a % 10) * (b % 10); a //= 10; b //= 10
    return s % 10
if TASKS == "matmul":  # ступень 4 (слова автора 14.12.2026: «Хм а попробуй научить его матрицы перемножать»)
    FAM = FAM + [("строка на столбец: Σ aₜ·bₜ mod 10", dotd)] + [(f"2×2: (A·B)[{i}][{j}] mod 10", lambda a, b, i=i, j=j: mmcell(a, b, i, j)) for i in (0, 1) for j in (0, 1)]
CELL = os.environ.get("KID_CELL", "rnn")  # gru — лучший апгрейд KIDLAB-01 волны 2
F = len(FAM); IN = 20 + F; H = 90 if CELL == "gru" else 128; C = 10; TRAIN_D = int(os.environ.get("KID_LEN", 3)); OOD_D = 10 if TRAIN_D >= 5 else 5  # KID_LEN=7 — лучшее KIDLAB-01 вместе с GRU
TEACH = [.4, .6, .8]
DAY = int(os.environ.get("KID_DAY", 20000)); NIGHT = DAY; B = 32; MASTER = .9; MAXSTAGE = 15; MEMN = 20000
# правило телефона по волнам 11–12 (KIDLAB-01): чтение от старшей цифры (msb) и сон «та же задача, новые числа» (dreamfresh) — как ветви kid/lab.py;
# KID_EMA — тень весов для считывания (волна 13): обучение и потоки чисел не трогает. Без этих ключей рост идёт бит в бит как прежде.
ORDER = os.environ.get("KID_ORDER", "lsb"); DREAMFRESH = int(os.environ.get("KID_DREAMFRESH", 0)); EMA = float(os.environ.get("KID_EMA", 0))
assert ORDER in ("lsb", "msb") and DREAMFRESH in (0, 1) and 0 <= EMA < 1
# KID_GROW — ступень, на входе в которую мозг дорастает +H новых нейронов (слова автора 14.12.2026: «давай новые уроки. давай растить дальше»):
# как ветвь grow волны DUP (kid/lab.py, dup_split="fresh"; R на матрицах 0,597 против 0,386 без роста, docs/2026-12-14_kid_dup.md). Без ключа — бит в бит как прежде.
GROW = int(os.environ.get("KID_GROW", -1))


def batch(rng, fams, nd=None, lo_d=1):
    """fams: семейства примеров; nd — число цифр (если None — 1..TRAIN_D). Возвращает X[T,n,IN], Y[n], A, Bv."""
    n = len(fams); T = nd or int(rng.integers(lo_d, TRAIN_D + 1))
    lo = 10 ** (T - 1) if nd else 0
    a = rng.integers(lo, 10 ** T, n); b = rng.integers(lo, 10 ** T, n)
    for i, f in enumerate(fams):
        if f == 7 and rng.random() < .5:
            while not isprime(int(a[i])): a[i] = rng.integers(max(lo, 2), 10 ** T)
    X = np.zeros((T, n, IN), np.float32)
    for t in range(T):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1; X[t, np.arange(n), 10 + (b // 10 ** t) % 10] = 1
    X[:, np.arange(n), 20 + np.asarray(fams)] = 1
    Y = np.array([FAM[f][1](int(x), int(y)) for f, x, y in zip(fams, a, b)])
    return X, Y


class RNN:
    K = ("Wx", "Wh", "bh", "Wo", "bo")
    def __init__(s, rng):
        s.p = {"Wx": rng.normal(0, IN ** -.5, (IN, H)).astype(np.float32), "Wh": (np.eye(H) * .5 + rng.normal(0, .5 * H ** -.5, (H, H))).astype(np.float32),
               "bh": np.zeros(H, np.float32), "Wo": rng.normal(0, H ** -.5, (H, C)).astype(np.float32), "bo": np.zeros(C, np.float32)}
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}; s.t = 0
        s.fisher = s.anchor = None
    def fwd(s, X):
        hs = [np.zeros((X.shape[1], H), np.float32)]
        for t in range(X.shape[0]): hs.append(np.tanh(X[t] @ s.p["Wx"] + hs[-1] @ s.p["Wh"] + s.p["bh"]))
        z = hs[-1] @ s.p["Wo"] + s.p["bo"]; z -= z.max(1, keepdims=True); P = np.exp(z); P /= P.sum(1, keepdims=True)
        return hs, P
    def grads(s, X, Y, w):
        hs, P = s.fwd(X); n = len(Y); d = P.copy(); d[np.arange(n), Y] -= 1; d *= (w / n)[:, None]
        g = {k: np.zeros_like(v) for k, v in s.p.items()}; g["Wo"] = hs[-1].T @ d; g["bo"] = d.sum(0)
        dh = d @ s.p["Wo"].T
        for t in range(X.shape[0] - 1, -1, -1):
            dz = dh * (1 - hs[t + 1] ** 2); g["Wx"] += X[t].T @ dz; g["Wh"] += hs[t].T @ dz; g["bh"] += dz.sum(0); dh = dz @ s.p["Wh"].T
        nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
        if nrm > 5: g = {k: v * 5 / nrm for k, v in g.items()}
        return g, P
    def step(s, X, Y, w, lr, ewc=0.):
        g, P = s.grads(X, Y, w); s.t += 1
        for k in s.p:
            if ewc and s.fisher is not None: g[k] = g[k] + ewc * s.fisher[k] * (s.p[k] - s.anchor[k])
            s.m[k] = .9 * s.m[k] + .1 * g[k]; s.v[k] = .999 * s.v[k] + .001 * g[k] ** 2
            s.p[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)
        return P
    def consolidate(s, mem, rng):
        f = {k: np.zeros_like(v) for k, v in s.p.items()}; idx = rng.choice(len(mem), min(1000, len(mem)), replace=False)
        for i in idx[:1000:25]:
            X, Y = mem[i]; g, _ = s.grads(X, Y, np.ones(len(Y), np.float32))
            for k in f: f[k] += g[k] ** 2
        new = {k: v / 40 for k, v in f.items()}
        s.fisher = new if s.fisher is None else {k: .5 * s.fisher[k] + new[k] for k in new}
        s.anchor = {k: v.copy() for k, v in s.p.items()}


def make_tests(seed=12345):
    r = np.random.default_rng(seed); out = []
    for f in range(F):
        ins = [batch(r, [f] * 100, nd=d) for d in range(1, TRAIN_D + 1)]  # по 100 на каждую длину 1..3
        out.append((ins, batch(r, [f] * 300, nd=OOD_D)))
    return out


def evaluate(net, tests):
    res = []
    for ins, (Xo, Yo) in tests:
        ok = conf = n = 0
        for X, Y in ins:
            _, P = net.fwd(X); ok += (P.argmax(1) == Y).sum(); conf += P.max(1).sum(); n += len(Y)
        _, Po = net.fwd(Xo); acc = ok / n
        res.append({"acc": float(acc), "self": float(max(0, conf / n - acc)), "ood": float((Po.argmax(1) == Yo).mean())})
    return res


def orient(n):
    """KID_ORDER=msb: цифры подаются от старшей к младшей — обёртка fwd, как order="msb" в kid/lab.py; обучение (grads) и проверки идут через неё."""
    if ORDER == "msb":
        f = n.fwd; n.fwd = lambda X, _f=f: _f(np.ascontiguousarray(X[::-1]))
    return n


def shadow(n, ema=None):
    """KID_EMA = β: тень весов, как ema в kid/lab.py — после каждого шага ema ← β·ema + (1 − β)·p. Ни веса, ни потоки чисел не трогает."""
    if not EMA: return n
    n.ema = ema if ema is not None else {k: v.copy() for k, v in n.p.items()}
    def step(X, Y, w, lr, ewc=0., _s=n.step):
        P = _s(X, Y, w, lr, ewc)
        for k in n.p: n.ema[k] = EMA * n.ema[k] + (1 - EMA) * n.p[k]
        return P
    n.step = step
    return n


def save(path, nets, meta, mem):
    arr = {}
    for who, n in nets.items():
        for k in type(n).K:
            arr[f"{who}.{k}"] = n.p[k]; arr[f"{who}.m.{k}"] = n.m[k]; arr[f"{who}.v.{k}"] = n.v[k]
            if n.fisher is not None: arr[f"{who}.F.{k}"] = n.fisher[k]; arr[f"{who}.A.{k}"] = n.anchor[k]
            if hasattr(n, "ema"): arr[f"{who}.ema.{k}"] = n.ema[k]
        meta[who + "_t"] = n.t
    np.savez_compressed(os.path.join(path, "state.npz"), **arr)
    json.dump(meta, open(os.path.join(path, "meta.json"), "w"), ensure_ascii=False, indent=1)
    # память малыша не сохраняется между запусками (размер); новый запуск копит её заново


def grow(a, k):  # дорастить входные строки Wx под новые семейства; старые веса не трогаются
    if k.split(".")[-1] in ("Wx", "Wz", "Wr", "Wn") and a.shape[0] < IN:
        return np.concatenate([a, np.zeros((IN - a.shape[0], a.shape[1]), a.dtype)])
    return a


def _setH(h):
    """H — и в этом модуле, и в импортированном kid2 (его читают gru.GRU и kid/dup.py; при запуске python3 kid2.py это разные объекты модуля)."""
    global H
    import kid2; H = kid2.H = int(h)


def grow_brain(nets, meta):
    """KID_GROW: малыш и близнец дорастают +H новых нейронов на входе в ступень — kid/dup.py, double(split="fresh"), как ветвь grow волны DUP:
    случайные входы, нулевые выходы, функция сохраняется (проверка — max|ΔP| на зонде 4547, как в kid/lab.py). Зёрна — свои потоки
    [день, ступень, 4548] у малыша и [день, ступень, 4549] у близнеца; потоки обучения не трогает. Тень весов (KID_EMA) растёт теми же новыми нейронами."""
    import dup
    Xp, _ = batch(np.random.default_rng(4547), list(range(F)) * 4, nd=7); out = {}
    for who, salt in (("kid", 4548), ("twin", 4549)):
        n = nets[who]; H0 = n.p["Wo"].shape[0]; _setH(H0); P0 = n.fwd(Xp)[1]  # H — свой у каждой сети: малыш уже вырос, близнец ещё нет
        dup.double(n, np.random.default_rng([meta["day"], meta["stage"], salt]), "fresh"); _setH(2 * H0)
        if hasattr(n, "ema"): n.ema = dup._fresh(n.ema, {k: n.p[k][:, H0:] for k in dup.IN_K + dup.U_K})
        out[who] = {"H": int(n.p["Wo"].shape[0]), "maxdP": float(np.abs(n.fwd(Xp)[1] - P0).max())}
    _setH(out["kid"]["H"]); meta["H"] = H; meta["grown"] = {"day": meta["day"], "stage": meta["stage"], "split": "fresh", **out}
    return out


def _net():
    if CELL == "gru":
        from gru import GRU; return GRU
    return RNN


def load(path):
    Net = _net()
    z0 = np.load(os.path.join(path, "state.npz")); meta = json.load(open(os.path.join(path, "meta.json"))); nets = {}
    z = {k: grow(z0[k], k) for k in z0.files}
    if "kid.Wo" in z: _setH(z["kid.Wo"].shape[0])  # мозг, выросший по KID_GROW, — H из состояния
    for who in ("kid", "twin"): meta["best"][who] += [0] * (F - len(meta["best"][who]))
    for who in ("kid", "twin"):
        n = Net(np.random.default_rng(0)); n.p = {k: z[f"{who}.{k}"] for k in Net.K}
        n.m = {k: z[f"{who}.m.{k}"] for k in Net.K}; n.v = {k: z[f"{who}.v.{k}"] for k in Net.K}; n.t = meta[who + "_t"]
        if f"{who}.F.Wo" in z: n.fisher = {k: z[f"{who}.F.{k}"] for k in Net.K}; n.anchor = {k: z[f"{who}.A.{k}"] for k in Net.K}
        nets[who] = orient(n)
    assert (meta.get("order", "lsb"), meta.get("dreamfresh", 0), meta.get("ema", 0.)) == (ORDER, DREAMFRESH, EMA), "состояние выращено с другими KID_ORDER / KID_DREAMFRESH / KID_EMA"
    nets["kid"] = shadow(nets["kid"], {k: z[f"kid.ema.{k}"] for k in Net.K} if "kid.ema.Wo" in z else None)
    return nets, meta


def run(days, out, state, budget):
    Net = _net()
    os.makedirs(out, exist_ok=True); os.makedirs(state, exist_ok=True); tests = make_tests()
    if os.path.exists(os.path.join(state, "state.npz")): nets, meta = load(state)
    else:
        nets = {"kid": shadow(orient(Net(np.random.default_rng(1)))), "twin": orient(Net(np.random.default_rng(1)))}
        meta = {"world": 2, "day": 0, "stage": 0, "sd": 0, "mood": 0., "best": {"kid": [0] * F, "twin": [0] * F}}
        if (ORDER, DREAMFRESH, EMA) != ("lsb", 0, 0.): meta.update(order=ORDER, dreamfresh=DREAMFRESH, ema=EMA)
    # учитель учится учить: стратегия урока = доля новой задачи; выбор по UCB, награда = 1 / дни до освоения урока
    meta.setdefault("teacher", {"arms": TEACH, "n": [0] * len(TEACH), "r": [0.] * len(TEACH), "cur": 1, "hist": []})
    mem, prio = [], []; t0 = time.time(); logp = os.path.join(state, "log.jsonl"); d0 = meta["day"]
    for _ in range(days):
        if time.time() - t0 > budget: print("стоп по времени", flush=True); break
        rng = np.random.default_rng(1000 + meta["day"]); meta["day"] += 1; st = meta["stage"]; kid, twin = nets["kid"], nets["twin"]
        cur = evaluate(kid, tests); err = np.array([1 - cur[f]["acc"] + cur[f]["self"] + .02 for f in range(st + 1)])
        dop = pain = 0.
        for i in range(0, DAY, B):
            pnew = meta["teacher"]["arms"][meta["teacher"]["cur"]]
            fk = [st if rng.random() < pnew else int(rng.choice(st + 1, p=err / err.sum())) for _ in range(B)]
            X, Y = batch(rng, fk); _, P = kid.fwd(X); cf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32)
            rpe = ok - cf; pn = (1 - ok) * cf; dop = .95 * dop + .05 * rpe.mean(); pain = .95 * pain + .05 * pn.mean()
            meta["mood"] = .995 * meta["mood"] + .005 * float(rpe.mean())
            kid.step(X, Y, (1 + 2 * pn).astype(np.float32), 1e-3 * (1 - .5 * i / DAY) * (1.2 if meta["mood"] > 0 else 1), ewc=20.)
            mem.append((list(fk), X.shape[0]) if DREAMFRESH else (X, Y)); prio.append(float(.05 + 2 * np.maximum(rpe, 0).mean() + .5 * pn.mean()))
            ft = [st if rng.random() < .6 else int(rng.integers(0, st + 1)) for _ in range(B)]
            Xt, Yt = batch(rng, ft); twin.step(Xt, Yt, np.ones(B, np.float32), 1e-3)
        if len(mem) > MEMN // B:
            keep = sorted(np.argsort(-np.array(prio) * rng.random(len(prio)))[:MEMN // B]); mem = [mem[i] for i in keep]; prio = [prio[i] for i in keep]
        pr = np.array(prio); pr /= pr.sum()
        for i in range(0, NIGHT, B):
            j = int(rng.choice(len(mem), p=pr)); X, Y = mem[j]
            if DREAMFRESH: X, Y = batch(rng, X, nd=Y)  # та же задача и длина, новые числа (как dreamfresh в kid/lab.py)
            kid.step(X, Y, np.ones(len(Y), np.float32), 5e-4, ewc=20.)
            Xt, Yt = batch(rng, [st] * B); twin.step(Xt, Yt, np.ones(B, np.float32), 1e-3)
        kid.consolidate([batch(rng, m[0], nd=m[1]) for m in mem] if DREAMFRESH else mem, rng)
        rec = {"day": meta["day"], "stage": st, "stage_name": FAM[st][0], "dopamine": round(float(dop), 4), "pain": round(float(pain), 4), "mood": round(meta["mood"], 4)}
        for who in ("kid", "twin"):
            ev = evaluate(nets[who], tests); seen = range(st + 1)
            for f in seen: meta["best"][who][f] = max(meta["best"][who][f], ev[f]["acc"])
            rec[who] = {"per": ev, "ignorance": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self_deception": float(np.mean([ev[f]["self"] for f in seen])),
                        "ood": float(np.mean([ev[f]["ood"] for f in seen])), "forgetting": float(np.mean([meta["best"][who][f] - ev[f]["acc"] for f in seen]))}
        if EMA and (meta["day"] % 10 == 0 or meta["day"] == d0 + days):  # тень — проверка раз в 10 дней (считывание, не обучение)
            sh = orient(Net(np.random.default_rng(0))); sh.p = kid.ema; ev = evaluate(sh, tests); seen = range(st + 1)
            rec["kid_ema"] = {"ignorance": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self_deception": float(np.mean([ev[f]["self"] for f in seen])),
                              "ood": float(np.mean([ev[f]["ood"] for f in seen]))}
        meta["sd"] += 1
        if st < F - 1 and (rec["kid"]["per"][st]["acc"] >= MASTER or meta["sd"] >= MAXSTAGE):
            T = meta["teacher"]; i = T["cur"]; T["n"][i] += 1; T["r"][i] += 1 / meta["sd"]
            T["hist"].append({"stage": st, "arm": T["arms"][i], "days": meta["sd"]})
            tot = sum(T["n"]); ucb = [(T["r"][j] / T["n"][j] + .3 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]
            T["cur"] = int(np.argmax(ucb)); rec["teacher"] = {"arm_used": T["arms"][i], "days": meta["sd"], "next_arm": T["arms"][T["cur"]]}
            meta["stage"] += 1; meta["sd"] = 0; rec["unlocked"] = FAM[meta["stage"]][0]
            if meta["stage"] == GROW and "grown" not in meta: rec["grow"] = grow_brain(nets, meta)
        open(logp, "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        k, t = rec["kid"], rec["twin"]
        print(f"день {rec['day']:4d} «{rec['stage_name']}»: малыш незн {k['ignorance']:.3f} самообм {k['self_deception']:.3f} вне {k['ood']:.3f} забыв {k['forgetting']:.3f}"
              f" | близнец незн {t['ignorance']:.3f} самообм {t['self_deception']:.3f} вне {t['ood']:.3f} забыв {t['forgetting']:.3f}", flush=True)
        if meta["day"] % 20 == 0: save(state, nets, meta, mem)
    save(state, nets, meta, mem); shutil.copy(logp, os.path.join(out, "log.jsonl"))


if __name__ == "__main__":
    run(int(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 300 * 60)
