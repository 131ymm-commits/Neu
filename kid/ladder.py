"""LADDER-01 — малыш растёт всю жизнь: лестница новых областей. План пилота — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md.
Машинерия — как в лаборатории (kid/lab.py, ветвь g7_msb_df без эмоций): GRU с формулами kid/gru.py и kid2.RNN.step/consolidate,
чтение от старшей цифры, длины 1–7, день и ночь (сон «новые числа», приоритет «good»), EWC λ 20, спад шага. Своя копия сети —
без глобальных kid2.H/kid2.IN (ветви разного размера идут в одном процессе); совпадение формул проверяет kid/test_ladder.py.
python3 kid/ladder.py <life|lifeA|lifeB|cause> <сид> <out.json> [масштаб=1] [процессов=4]   (lifeA + lifeB = life; деление — ради запаса по времени)
Масштаб 10 — сухой прогон: детство и бюджет области ÷10 (сутки, замеры и формулы те же)."""
import hashlib, json, os, sys, time
import numpy as np
os.environ.setdefault("KID_TASKS", "matmul")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2
assert len(kid2.FAM) == 29, "kid2 импортирован без KID_TASKS=matmul"

sig = lambda x: 1 / (1 + np.exp(-x))
C = 10; B = 32; DAY = 10000; MEMB = 20000 // B; LR = 1e-3; EWC = 20.
IN_SCALE = 49  # масштаб начальных входных весов — как у лаборатории с 29 задачами (IN 49)
NCODE = 63; IN = 20 + NCODE
IN_K = ("Wz", "Wr", "Wn"); U_K = ("Uz", "Ur", "Un"); B_K = ("bz", "br", "bn"); W_MAT = IN_K + U_K + ("Wo",)
ONES = np.ones(B, np.float32)


# ---------------------------------------------------------------- задачи
def _dig(x, t): return x // 10 ** t % 10
def _nd(a, b): return max(len(str(a)), len(str(b)))
def _digs(a): return [int(ch) for ch in str(a)][::-1]  # от младшей
TASK_NAMES = [n for n, _ in kid2.FAM]; TASK = [f for _, f in kid2.FAM]
EXTRA = [  # область 3 (коды 29–34): новый вид ответа — место и счёт
    ("место наибольшей цифры a", lambda a, b: min(9, int(np.argmax(_digs(a))))),
    ("сколько разрядов, где цифра a больше цифры b", lambda a, b: min(9, sum(_dig(a, t) > _dig(b, t) for t in range(_nd(a, b))))),
    ("число различных цифр a", lambda a, b: min(9, len(set(str(a))))),
    ("цифра a в разряде (b mod 7)", lambda a, b: _dig(a, b % 7)),
    ("самая частая цифра a", lambda a, b: max(range(10), key=lambda d: (str(a).count(str(d)), -d))),
    ("место наименьшей цифры a", lambda a, b: min(9, int(np.argmin(_digs(a))))),
    # замена 1′ (коды 35–40): новые операции
    ("(a+b) mod 7", lambda a, b: (a + b) % 7), ("(a·b) mod 9", lambda a, b: a * b % 9), ("|a−b| mod 10", lambda a, b: abs(a - b) % 10),
    ("(a+2b) mod 10", lambda a, b: (a + 2 * b) % 10), ("a mod 6", lambda a, b: a % 6), ("(a+b) mod 4", lambda a, b: (a + b) % 4)]
EXTRA += [(f"(A+B)[{i}][{j}] mod 10", lambda a, b, i=i, j=j: (kid2.mtx(a)[i][j] + kid2.mtx(b)[i][j]) % 10) for i in (0, 1) for j in (0, 1)]  # замена 2′ (41–45)
EXTRA += [("след A·B mod 10", lambda a, b: (kid2.mmcell(a, b, 0, 0) + kid2.mmcell(a, b, 1, 1)) % 10),
          # замена 3′ (коды 46–50): счёт по цифрам
          ("число цифр a", lambda a, b: min(9, len(str(a)))), ("число нулей a", lambda a, b: min(9, str(a).count("0"))),
          ("число чётных цифр a", lambda a, b: min(9, sum(int(ch) % 2 == 0 for ch in str(a)))),
          ("число совпадений цифр a и b по разрядам", lambda a, b: min(9, sum(_dig(a, t) == _dig(b, t) for t in range(_nd(a, b))))),
          ("число цифр a больше 4", lambda a, b: min(9, sum(int(ch) > 4 for ch in str(a))))]
for n_, f_ in EXTRA: TASK_NAMES.append(n_); TASK.append(f_)
assert len(TASK) == 51
CHILD = list(range(16)); AREAS = {1: list(range(16, 24)), 2: list(range(24, 29)), 3: list(range(29, 35))}
REPL = {1: list(range(35, 41)), 2: list(range(41, 46)), 3: list(range(46, 51))}
HIDDEN = list(range(51, 59)); PROBE = [59, 60, 61, 62]  # 51–58 — отложенная область проверяющего (чёрный ящик), 59–62 — зонд
assert not set(CHILD) & set(sum(AREAS.values(), [])) and max(PROBE) < NCODE


def batch(rng, codes, nd=None):
    """Как kid2.batch при TRAIN_D = 7: X[T, n, IN] от младшей цифры (сеть читает от старшей), Y[n]."""
    n = len(codes); T = nd or int(rng.integers(1, 8))
    lo = 10 ** (T - 1) if nd else 0
    a = rng.integers(lo, 10 ** T, n); b = rng.integers(lo, 10 ** T, n)
    for i, f in enumerate(codes):
        if f == 7 and rng.random() < .5:
            while not kid2.isprime(int(a[i])): a[i] = rng.integers(max(lo, 2), 10 ** T)
    X = np.zeros((T, n, IN), np.float32)
    for t in range(T):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1; X[t, np.arange(n), 10 + (b // 10 ** t) % 10] = 1
    X[:, np.arange(n), 20 + np.asarray(codes)] = 1
    Y = np.array([TASK[f](int(x), int(y)) if f < len(TASK) else 0 for f, x, y in zip(codes, a, b)])  # коды зонда 59–62: метки задаёт зонд
    return X, Y


# ---------------------------------------------------------------- сеть (формулы kid/gru.py, kid2.RNN.step/consolidate)
def init_p(rng, H):
    g = lambda a, b, sc: rng.normal(0, sc ** -.5, (a, b)).astype(np.float32); z = lambda n: np.zeros(n, np.float32)
    return {"Wz": g(IN, H, IN_SCALE), "Uz": g(H, H, H), "bz": z(H), "Wr": g(IN, H, IN_SCALE), "Ur": g(H, H, H), "br": z(H),
            "Wn": g(IN, H, IN_SCALE), "Un": g(H, H, H), "bn": z(H), "Wo": g(H, C, H), "bo": z(C)}


class Net:
    K = ("Wz", "Uz", "bz", "Wr", "Ur", "br", "Wn", "Un", "bn", "Wo", "bo")
    def __init__(s, rng=None, H=90, p=None):
        s.p = p if p is not None else init_p(rng, H)
        s.reset_adam(); s.fisher = s.anchor = None; s.mask = s.frozen = None; s.te = None
    @property
    def H(s): return s.p["Wo"].shape[0]
    def reset_adam(s): s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}; s.t = 0; s.te = None
    # te — свой счётчик шагов Adam у записей (только после reinit_units, L_int4/L_int4_rand): сброшенная запись получает поправку
    # на смещение как у свежей сети; у остальных te = t, и их шаг тот же, что по общему счётчику (проверяющий, р2 № 10)
    def fwd(s, X):
        X = np.ascontiguousarray(X[::-1])  # чтение от старшей цифры (как order="msb" лаборатории)
        p = s.p; h = np.zeros((X.shape[1], s.H), np.float32); cache = []
        for t in range(X.shape[0]):
            x = X[t]; z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
            n = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"]); hn = (1 - z) * n + z * h
            cache.append((x, h, z, r, n)); h = hn
        zz = h @ p["Wo"] + p["bo"]; zz -= zz.max(1, keepdims=True); P = np.exp(zz); P /= P.sum(1, keepdims=True)
        return (cache, h), P
    def grads(s, X, Y, w):
        (cache, hT), P = s.fwd(X); p = s.p; n_ = len(Y); d = P.copy(); d[np.arange(n_), Y] -= 1; d *= (w / n_)[:, None]
        g = {k: np.zeros_like(v) for k, v in p.items()}; g["Wo"] = hT.T @ d; g["bo"] = d.sum(0); dh = d @ p["Wo"].T
        for t in range(len(cache) - 1, -1, -1):
            x, h, z, r, n = cache[t]
            dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
            dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
            drh = dan @ p["Un"].T; dr = drh * h; dhp += drh * r
            daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp += daz @ p["Uz"].T
            dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp += dar @ p["Ur"].T
            dh = dhp
        if s.mask is not None: g = {k: v * s.mask[k] for k, v in g.items()}  # заморозка: градиент замороженных — 0 до отсечения нормы
        nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
        if nrm > 5: g = {k: v * 5 / nrm for k, v in g.items()}
        return g, P
    def step(s, X, Y, w, lr, ewc=0.):
        g, P = s.grads(X, Y, w); s.t += 1
        if s.te is not None:  # у записей ровно два значения te: t и t − te0 (reinit_units) — поправка двумя скалярами (р3: шаг L_int4 был в 2–6 раз дольше)
            a1, a2 = np.float32(1 - .9 ** s.t), np.float32(1 - .999 ** s.t)
            b1, b2 = np.float32(1 - .9 ** (s.t - s.te0)), np.float32(1 - .999 ** (s.t - s.te0))
        for k in s.p:
            if ewc and s.fisher is not None: g[k] = g[k] + ewc * s.fisher[k] * (s.p[k] - s.anchor[k])
            if s.mask is not None: g[k] = g[k] * s.mask[k]
            s.m[k] = .9 * s.m[k] + .1 * g[k]; s.v[k] = .999 * s.v[k] + .001 * g[k] ** 2
            if s.te is None: s.p[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)
            else:
                s.te[k] += 1; same = s.te[k] == s.t  # te — int64 (не float32, р3): у записей с te = t поправка — тот же скаляр, что у общего счётчика
                c1 = np.where(same, a1, b1); c2 = np.where(same, a2, b2)
                s.p[k] -= lr * (s.m[k] / c1) / (np.sqrt(s.v[k] / c2) + 1e-8)
            if s.mask is not None: s.p[k] = np.where(s.mask[k] > 0, s.p[k], s.frozen[k])  # страховка: замороженные возвращаются
        return P
    def consolidate(s, mem, r, make=None):
        """Как kid2.RNN.consolidate (40 в делителе при 25 пачках из 625 — как в лаборатории). make — пачка из записи памяти."""
        make = make or (lambda rr, m: batch(rr, m[0], nd=m[1]))
        f = {k: np.zeros_like(v) for k, v in s.p.items()}; idx = r.choice(len(mem), min(1000, len(mem)), replace=False)
        for i in idx[:1000:25]:
            X, Y = make(r, mem[i]); g, _ = s.grads(X, Y, np.ones(len(Y), np.float32))
            for k in f: f[k] += g[k] ** 2
        new = {k: v / 40 for k, v in f.items()}
        s.fisher = new if s.fisher is None else {k: .5 * s.fisher[k] + new[k] for k in new}
        s.anchor = {k: v.copy() for k, v in s.p.items()}


def copy_net(n):
    q = Net(p={k: v.copy() for k, v in n.p.items()}); q.m = {k: v.copy() for k, v in n.m.items()}; q.v = {k: v.copy() for k, v in n.v.items()}; q.t = n.t
    if n.te is not None: q.te = {k: v.copy() for k, v in n.te.items()}; q.te0 = n.te0
    if n.fisher is not None: q.fisher = {k: v.copy() for k, v in n.fisher.items()}; q.anchor = {k: v.copy() for k, v in n.anchor.items()}
    if n.mask is not None: q.mask = {k: v.copy() for k, v in n.mask.items()}; q.frozen = {k: v.copy() for k, v in n.frozen.items()}
    return q


def fp(n):
    h = hashlib.sha256()
    for k in Net.K: h.update(np.ascontiguousarray(n.p[k]).tobytes())
    return h.hexdigest()[:16]


# ---------------------------------------------------------------- рост и вмешательства
def new_entries(Ho, Hn):
    """Маска записей новых нейронов Ho..Hn−1: их входы (столбцы), выходы (строки U и Wo), смещения."""
    m = {}
    for k in IN_K: a = np.zeros((IN, Hn), bool); a[:, Ho:] = True; m[k] = a
    for k in U_K: a = np.zeros((Hn, Hn), bool); a[:, Ho:] = True; a[Ho:, :] = True; m[k] = a
    for k in B_K: a = np.zeros(Hn, bool); a[Ho:] = True; m[k] = a
    a = np.zeros((Hn, C), bool); a[Ho:] = True; m["Wo"] = a; m["bo"] = np.zeros(C, bool)
    return m


def _pad_fisher(net, Ho, Hn, newp):
    """После роста: Adam сброшен целиком (t = 0); важность EWC новых записей 0, старые — как были; якорь новых — их веса."""
    net.reset_adam()
    if net.fisher is not None:
        ne = new_entries(Ho, Hn); F, A = {}, {}
        for k in Net.K:
            f = np.zeros_like(newp[k]); a = newp[k].copy(); sl = tuple(slice(0, d) for d in net.fisher[k].shape)
            f[sl] = net.fisher[k]; a[sl] = net.anchor[k]; f[ne[k]] = 0; a[ne[k]] = newp[k][ne[k]]
            F[k] = f; A[k] = a
        net.fisher, net.anchor = F, A


def grow_fresh(net, rng, k, freeze=False):
    """+k свежих нейронов: входы N(0, 49^−½) и N(0, Hn^−½) от всех источников, выходы (к старым и в ответ) 0 — функция сохраняется.
    freeze — заморожены все старые нейроны: их входы, строки Wo и bo (связи новые → старые остаются 0)."""
    Ho = net.H; Hn = Ho + k; p = net.p; q = {}
    R = {kk: rng.normal(0, IN_SCALE ** -.5, (IN, k)).astype(np.float32) for kk in IN_K}
    R.update({kk: rng.normal(0, Hn ** -.5, (Hn, k)).astype(np.float32) for kk in U_K})
    for kk in IN_K: q[kk] = np.concatenate([p[kk], R[kk]], 1)
    for kk in B_K: q[kk] = np.concatenate([p[kk], np.zeros(k, np.float32)])
    for kk in U_K: u = np.zeros((Hn, Hn), np.float32); u[:Ho, :Ho] = p[kk]; u[:, Ho:] = R[kk]; q[kk] = u
    q["Wo"] = np.concatenate([p["Wo"], np.zeros((k, C), np.float32)]); q["bo"] = p["bo"].copy()
    old_mask = net.mask
    net.p = q; _pad_fisher(net, Ho, Hn, q)  # сначала новые веса: сброс Adam — по их форме
    if freeze:
        tr = {kk: np.zeros_like(v, dtype=np.float32) for kk, v in q.items()}
        for kk in IN_K + U_K: tr[kk][:, Ho:] = 1
        for kk in B_K: tr[kk][Ho:] = 1
        tr["Wo"][Ho:] = 1
        net.mask = tr; net.frozen = {kk: v.copy() for kk, v in q.items()}
    else:
        assert old_mask is None
    return Hn


def grow_dup(net, rng, k):
    """+k копий случайных нейронов (выходы делятся α / 1 − α поэлементно, как kid/dup.py и genome.dup_subset; функция сохраняется).
    Adam сброшен целиком, важность EWC копий 0 (р1 № 7), якорь — по той же карте, что веса."""
    Ho = net.H; idx = np.sort(rng.choice(Ho, k, replace=False)); Hn = Ho + k
    f = lambda s_: rng.random(s_, dtype=np.float32)
    A = {kk: f((k, Hn)) for kk in U_K}; A["Wo"] = f((k, C))
    def smap(p, A):
        q = {}
        for kk in IN_K: q[kk] = np.concatenate([p[kk], p[kk][:, idx]], 1)
        for kk in B_K: q[kk] = np.concatenate([p[kk], p[kk][idx]])
        for kk in U_K + ("Wo",):
            w = np.concatenate([p[kk], p[kk][:, idx]], 1) if kk in U_K else p[kk]; rows = w[idx]
            if A is None: top, new = w, rows
            else: w1 = (A[kk] * rows).astype(np.float32); top = w.copy(); top[idx] = w1; new = rows - w1
            q[kk] = np.concatenate([top, new], 0)
        q["bo"] = p["bo"].copy()
        return {kk: q[kk].astype(np.float32) for kk in p}
    q = smap(net.p, A)
    if net.fisher is not None:
        F = smap(net.fisher, None); An = smap(net.anchor, A); ne = new_entries(Ho, Hn)
        for kk in Net.K: F[kk][ne[kk]] = 0
        net.fisher, net.anchor = F, An
    net.p = q; net.reset_adam()
    return idx


def fresh_q(rng, H): return init_p(rng, H)


def shrink_perturb(net, rng, lam=.6, sig_=.01):
    """Ash и Adams (1910.08475, §4; рис. 7): p ← λ·p + σ·q, q — новая начальная сеть. Adam сброшен; якорь = веса."""
    q = fresh_q(rng, net.H); net.p = {k: (lam * net.p[k] + sig_ * q[k]).astype(np.float32) for k in Net.K}
    net.reset_adam()
    if net.fisher is not None: net.anchor = {k: v.copy() for k, v in net.p.items()}


def probe_set(codes, n_per=32, salt=7004):
    """Зонд порчи и насыщения: на каждую длину 1–7 — n_per·⌈…⌉ примеров по кругу задач codes (зёрна [salt, T])."""
    out = []
    for T in range(1, 8):
        cc = [codes[i % len(codes)] for i in range(max(n_per, len(codes)) * 3)]
        out.append(batch(np.random.default_rng([salt, T]), cc, nd=T))
    return out


def kl_damage(P0s, net, probe):
    tot = n = 0.
    for (X, _), P0 in zip(probe, P0s):
        P1 = net.fwd(X)[1]; tot += float((P0 * (np.log(P0 + 1e-12) - np.log(P1 + 1e-12))).sum()); n += len(P0)
    return tot / n


def norm_noise(p, eps, sigma):
    """(p + σ·rms(p)·ε)·‖p‖/‖p + σ·rms(p)·ε‖ по тензору: норма каждого тензора сохраняется."""
    q = {}
    for k, v in p.items():
        nv = np.linalg.norm(v)
        if nv == 0: q[k] = v.copy(); continue
        w = v + sigma * (nv / np.sqrt(v.size)) * eps[k]; q[k] = (w * (nv / np.linalg.norm(w))).astype(np.float32)
    return q


def match_damage(net, target, probe, rng, iters=40):
    """Равная порча без сжатия: σ делением пополам, чтобы KL(до ‖ после) на зонде = target. Возвращает (σ, достигнутый KL)."""
    P0s = [net.fwd(X)[1] for X, _ in probe]; eps = {k: rng.normal(0, 1, v.shape).astype(np.float32) for k, v in net.p.items()}
    base = net.p
    def kl(sg):
        net.p = norm_noise(base, eps, sg); d = kl_damage(P0s, net, probe); net.p = base; return d
    lo, hi = 0., 1.
    while kl(hi) < target and hi < 1e3: lo, hi = hi, hi * 2
    for _ in range(iters):
        mid = (lo + hi) / 2
        if kl(mid) < target: lo = mid
        else: hi = mid
    net.p = norm_noise(base, eps, hi); return hi, kl_damage(P0s, net, probe)


def sat_score(net, probe):
    """Доля (пример, шаг) зонда, где z > 0,99, или z < 0,01, или |n| > 0,99; ещё доля «спящих» (ср. |h| < 0,01)."""
    cnt = np.zeros(net.H); tot = 0; habs = np.zeros(net.H)
    for X, _ in probe:
        (cache, _), _ = net.fwd(X)
        for (_, h, z, r, n) in cache:
            cnt += ((z > .99) | (z < .01) | (np.abs(n) > .99)).sum(0); habs += np.abs(h).sum(0); tot += len(h)
    return cnt / tot, habs / tot


def reinit_units(net, rng, idx):
    """Переинициализация нейронов idx: входы заново (N(0, 49^−½), N(0, H^−½)), смещения 0; выходы (строки U и Wo) 0.
    Моменты Adam и важность EWC этих записей 0, их счётчик поправки Adam 0 (net.te; р2 № 10); якорь = веса."""
    H = net.H; idx = np.asarray(idx); p = {k: v.copy() for k, v in net.p.items()}; k_ = len(idx)
    for kk in IN_K: p[kk][:, idx] = rng.normal(0, IN_SCALE ** -.5, (IN, k_)).astype(np.float32)
    for kk in U_K: p[kk][:, idx] = rng.normal(0, H ** -.5, (H, k_)).astype(np.float32)
    for kk in B_K: p[kk][idx] = 0
    for kk in U_K: p[kk][idx, :] = 0
    p["Wo"][idx, :] = 0
    touched = {kk: np.zeros(v.shape, bool) for kk, v in p.items()}
    for kk in IN_K + U_K: touched[kk][:, idx] = True
    for kk in U_K: touched[kk][idx, :] = True
    for kk in B_K: touched[kk][idx] = True
    touched["Wo"][idx, :] = True
    net.te = {kk: np.full(net.p[kk].shape, net.t, np.int64) for kk in Net.K}; net.te0 = net.t  # момент сброса (р3)
    for kk in Net.K:
        net.m[kk][touched[kk]] = 0; net.v[kk][touched[kk]] = 0; net.te[kk][touched[kk]] = 0
        if net.fisher is not None: net.fisher[kk][touched[kk]] = 0
    net.p = p
    if net.fisher is not None: net.anchor = {k: v.copy() for k, v in net.p.items()}


def norm_scale(net, rng, up=False):
    """Матрицы весов (не смещения) — к норме свежей сети (up: обратная доза — норма вверх во столько же раз). Возвращает множители."""
    q = fresh_q(rng, net.H); fac = {}
    for k in W_MAT:
        a, b = np.linalg.norm(net.p[k]), np.linalg.norm(q[k]); fac[k] = float(a / b if up else b / a)
        net.p[k] = (net.p[k] * fac[k]).astype(np.float32)
    if net.fisher is not None: net.anchor = {k: v.copy() for k, v in net.p.items()}
    return fac


def diag(net, probe):
    s, ha = sat_score(net, probe)
    vh = float(np.mean([np.sqrt(net.v[k] / max(1 - .999 ** net.t, 1e-12)).mean() for k in Net.K])) if net.t else 0.
    return {"H": net.H, "norm": {k: float(np.linalg.norm(net.p[k])) for k in Net.K}, "sat": float(s.mean()), "dormant": float((ha < .01).mean()),
            "adam_t": int(net.t), "adam_sqrt_v": vh, "fp": fp(net)}


# ---------------------------------------------------------------- замеры
_SETS = {}
def _evalset(kind, codes):
    key = (kind, tuple(codes))
    if key not in _SETS:
        if kind == "curve": per = [(T, 50, [7001]) for T in range(1, 8)]
        elif kind == "ret": per = [(T, 100, [7002]) for T in range(1, 8)]
        else: per = [(10, 100, [7003])]
        sets = []
        for T, n, salt in per:
            Xs, Ys, cs = [], [], []
            for c in codes:
                X, Y = batch(np.random.default_rng(salt + [c, T]), [c] * n, nd=T); Xs.append(X); Ys.append(Y); cs += [c] * n
            sets.append((np.concatenate(Xs, 1), np.concatenate(Ys), np.array(cs)))
        _SETS[key] = sets
    return _SETS[key]


def evaluate(net, codes, kind):
    """Точность и средняя уверенность по задаче: {код: [точность, уверенность]}."""
    ok = {c: 0 for c in codes}; cf = {c: 0. for c in codes}; nn = {c: 0 for c in codes}
    for X, Y, cs in _evalset(kind, codes):
        P = net.fwd(X)[1]; hit = P.argmax(1) == Y; mx = P.max(1)
        for c in codes:
            m = cs == c; ok[c] += int(hit[m].sum()); cf[c] += float(mx[m].sum()); nn[c] += int(m.sum())
    return {str(c): [round(ok[c] / nn[c], 6), round(cf[c] / nn[c], 6)] for c in codes}


def chance(codes, kind="ret"):
    """Угадывание по задаче — доля самого частого ответа набора (удержания или, kind="ood", вне диапазона: 10 цифр)."""
    out = {}
    for c in codes:
        Y = np.concatenate([Y_[cs == c] for _, Y_, cs in _evalset(kind, codes)]); out[str(c)] = float(np.bincount(Y, minlength=10).max() / len(Y))
    return out


def curve_point(net, codes): return [v[0] for v in evaluate(net, codes, "curve").values()]


# ---------------------------------------------------------------- жизнь: сутки и период
ARM = {"child": 0, "child_nb": 1, "base": 10, "a_freeze": 11, "a_grow": 12, "a_dup": 13, "g_sp": 14, "g_dmg": 15, "g_sp_noarea": 16,
       "base_noarea": 17, "R90": 20, "R90alt": 21, "Rsize": 22, "R90slow2": 23, "R90slow4": 24, "R90dmg": 25,
       "L_base_L1": 30, "L_base_L2": 31, "L_base_L3": 32, "L_int1": 33, "L_int2": 34, "L_int3": 35, "L_int3_dmg": 36, "L_int3_up": 37,
       "L_int4": 38, "L_int4_rand": 39, "L_int5": 40, "LR90": 45, "LR90nb": 46, "LR90alt": 47}
AID = {"child": 0, "noarea": 9, "learn1": 11}  # потоки уроков: детство, период без области, обучаемость (область 1, s = 1); области «жизни» — 1, 2, 3


def lessons(r, new, old, s):
    """Одна дневная пачка: пример из новой области с вероятностью s, иначе из прежних поровну. Расход потока от ветви не зависит."""
    u = r.random(B); jn = r.integers(0, max(len(new), 1), B); jo = r.integers(0, max(len(old), 1), B)
    codes = [int(new[jn[q]]) if (new and (not old or u[q] < s)) else int(old[jo[q]]) for q in range(B)]
    X, Y = batch(r, codes)
    return codes, X, Y


def live_day(net, st, seed, aid, arm, day, new, old, s, brakes=True, slow=1):
    r = np.random.default_rng([seed, 1, aid, day]); rn = np.random.default_rng([seed, 2, ARM[arm], aid, day])
    rc = np.random.default_rng([seed, 3, ARM[arm], aid, day]); ewc = EWC if brakes else 0.
    for i in range(0, DAY, B):
        codes, X, Y = lessons(r, new, old, s); st["cnt"] += 1
        if st["cnt"] % slow: continue
        P = net.step(X, Y, ONES, LR * ((1 - .5 * i / DAY) if brakes else 1), ewc)  # P — до шага (тот же расчёт, что отдельный fwd лаборатории)
        cf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32); rpe = ok - cf; pn = (1 - ok) * cf
        st["mem"].append((codes, X.shape[0])); st["prio"].append(.05 + 2 * np.maximum(rpe, 0).mean() + .5 * pn.mean())
    if len(st["mem"]) > MEMB:
        keep = sorted(np.argsort(-np.array(st["prio"]) * rn.random(len(st["prio"])))[:MEMB])
        st["mem"] = [st["mem"][i] for i in keep]; st["prio"] = [st["prio"][i] for i in keep]
    pr = np.array(st["prio"], float); pr /= pr.sum()
    for i in range(0, DAY, B):
        st["cnt"] += 1
        if st["cnt"] % slow: continue
        j = int(rn.choice(len(st["mem"]), p=pr)); X, Y = batch(rn, st["mem"][j][0], nd=st["mem"][j][1])
        net.step(X, Y, ONES, LR * (.5 if brakes else 1), ewc)
    if ewc: net.consolidate(st["mem"], rc)


def new_state(): return {"mem": [], "prio": [], "cnt": 0}
def copy_state(st): return {"mem": list(st["mem"]), "prio": list(st["prio"]), "cnt": st["cnt"]}


def period(net, st, seed, aid, arm, ndays, new, old, s, brakes=True, slow=1, every=4):
    """Период уроков; кривая — точность по задачам new в сутки 0 и каждые every суток."""
    curve = [curve_point(net, new)] if new else []
    for d in range(ndays):
        # замедленная ссылка (R90slow2/4) учится целыми сутками — каждые slow-е сутки (день, ночь, консолидация): тогда она —
        # тот же процесс R90 во времени t/slow (по распределению), и ожидаемый FT из префикса R90 известен (проверяющий, р2)
        if d % slow == 0: live_day(net, st, seed, aid, arm, d, new, old, s, brakes)
        if new and (d + 1) % every == 0: curve.append(curve_point(net, new))
    return curve


# ---------------------------------------------------------------- задания
def days(sc): return {"L1": 160 // sc, "L2": 480 // sc, "L3": 1440 // sc, "area": 480 // sc, "probe": 2000 // sc}
ALL = CHILD + sum(AREAS.values(), [])


def ret(net): return {"in": evaluate(net, ALL, "ret"), "ood": evaluate(net, ALL, "ood")}


def run_child(seed, sc, brakes=True):
    t0 = time.time(); D = days(sc); net = Net(np.random.default_rng([seed, 4, 0]), 90); st = new_state(); snaps = {}; curve = []
    arm = "child" if brakes else "child_nb"; marks = {D["L1"]: "L1", D["L2"]: "L2", D["L3"]: "L3"}
    for d in range(D["L3"]):
        live_day(net, st, seed, AID["child"], arm, d, CHILD, [], 1., brakes)
        if (d + 1) % max(1, 40 // sc) == 0: curve.append(curve_point(net, CHILD))
        if d + 1 in marks and (brakes or marks[d + 1] == "L3"):
            snaps[marks[d + 1]] = (copy_net(net), copy_state(st))
    pr = probe_set(CHILD)
    info = {L: {"ret": ret(n), "diag": diag(n, pr)} for L, (n, _) in snaps.items()}
    return {"arm": arm, "snaps": snaps, "curve": curve, "info": info, "sec": time.time() - t0}


def entry(arm, net, st, seed, area, seen):
    """Вмешательство на входе в область (ветви «жизни»). Возвращает событие для журнала."""
    pr = probe_set(seen); P0 = [net.fwd(X)[1] for X, _ in pr]; ev = {"H0": net.H}
    if arm in ("a_freeze", "a_grow"):
        grow_fresh(net, np.random.default_rng([seed, 5, area]), 30, freeze=(arm == "a_freeze"))  # общий поток (р2 № 15)
    elif arm == "a_dup":
        ev["idx"] = grow_dup(net, np.random.default_rng([seed, 5, ARM[arm], area]), 30).tolist()
    elif arm in ("g_sp", "g_sp_noarea"):
        shrink_perturb(net, np.random.default_rng([seed, 6, 1, area]))
    elif arm == "g_dmg":
        trial = copy_net(net); shrink_perturb(trial, np.random.default_rng([seed, 6, 1, area])); target = kl_damage(P0, trial, pr)
        sg, got = match_damage(net, target, pr, np.random.default_rng([seed, 6, 2, area])); net.reset_adam()
        if net.fisher is not None: net.anchor = {k: v.copy() for k, v in net.p.items()}
        ev.update(target=target, sigma=sg)
    ev.update(H=net.H, kl=kl_damage(P0, net, pr), maxdP=float(max(np.abs(net.fwd(X)[1] - p0).max() for (X, _), p0 in zip(pr, P0))))
    return ev


def run_chain(seed, sc, arm, snap):
    t0 = time.time(); D = days(sc); net, st = copy_net(snap[0]), copy_state(snap[1]); out = []; seen = list(CHILD)
    for area in (1, 2, 3):
        rp = evaluate(net, REPL[area], "ret") if arm == "base" else None  # новизна замены — до входа, как новизна области (р2 № 13)
        ev = entry(arm, net, st, seed, area, seen)
        r0 = ret(net); cur = period(net, st, seed, area, arm, D["area"], AREAS[area], seen, .5)
        out.append({"area": area, "event": ev, "curve": cur, "ret_start": r0, "ret_end": ret(net), "diag": diag(net, probe_set(seen + AREAS[area])), "fp": fp(net)})
        if rp is not None: out[-1]["repl_start"] = rp
        seen = seen + AREAS[area]
    return {"arm": arm, "areas": out, "sec": time.time() - t0}


def run_noarea(seed, sc, arm, snap):
    t0 = time.time(); D = days(sc); net, st = copy_net(snap[0]), copy_state(snap[1])
    ev = entry(arm, net, st, seed, 1, list(CHILD)) if arm == "g_sp_noarea" else {}
    r0 = ret(net); period(net, st, seed, AID["noarea"], arm, D["area"], [], CHILD, 0.)
    return {"arm": arm, "event": ev, "ret_start": r0, "ret_end": ret(net), "fp": fp(net), "sec": time.time() - t0}


def run_ref(seed, sc, area, H, kind="R90"):
    """Свежая ссылка «жизни» на области area: R90, R90alt (другое зерно), Rsize (H 120/150/180), R90slow2/4, R90dmg."""
    t0 = time.time(); D = days(sc); seen = CHILD + sum((AREAS[a] for a in range(1, area)), [])
    net = Net(np.random.default_rng([seed, 4, 2 if kind == "R90alt" else 1, area, H]), H); slow = {"R90slow2": 2, "R90slow4": 4}.get(kind, 1)
    if kind == "R90dmg":
        rm = np.random.default_rng([seed, 8]); net.mask = {k: (rm.random(v.shape) < .5).astype(np.float32) for k, v in net.p.items()}
        net.frozen = {k: v.copy() for k, v in net.p.items()}
    st = new_state(); cur = period(net, st, seed, area, kind, D["area"], AREAS[area], seen, .5, slow=slow)
    return {"arm": kind, "area": area, "H": H, "curve": cur, "ret_end": ret(net), "fp": fp(net), "sec": time.time() - t0}


def learn_entry(arm, net, seed):
    """Вмешательства В3 на копии снимка перед областью 1 («обучаемость»)."""
    pr = probe_set(CHILD); P0 = [net.fwd(X)[1] for X, _ in pr]; ev = {}
    if arm == "L_int3": ev["factor"] = norm_scale(net, np.random.default_rng([seed, 6, 3, 1]))
    elif arm == "L_int3_up": ev["factor"] = norm_scale(net, np.random.default_rng([seed, 6, 3, 1]), up=True)
    elif arm == "L_int3_dmg":
        trial = copy_net(net); norm_scale(trial, np.random.default_rng([seed, 6, 3, 1])); target = kl_damage(P0, trial, pr)
        sg, _ = match_damage(net, target, pr, np.random.default_rng([seed, 6, 33, 1]))
        if net.fisher is not None: net.anchor = {k: v.copy() for k, v in net.p.items()}
        ev.update(target=target, sigma=sg)
    elif arm in ("L_int4", "L_int4_rand"):
        k = int(round(.25 * net.H))
        if arm == "L_int4": s, _ = sat_score(net, pr); idx = np.sort(np.argsort(-s, kind="stable")[:k])
        else: idx = np.sort(np.random.default_rng([seed, 6, 44, 1]).choice(net.H, k, replace=False))
        reinit_units(net, np.random.default_rng([seed, 6, 4, 1]), idx); ev["idx"] = idx.tolist()
    elif arm == "L_int5": net.reset_adam()
    ev["kl"] = kl_damage(P0, net, pr)
    return ev


def fresh_learn_net(seed, arm):
    """Свежая сеть «обучаемости»: LR90 и LR90nb — зерно [сид, 4, 3, 1, 90]; LR90alt — своё зерно [сид, 4, 4, 1, 90] (нуль шкалы В3
    «свежая против свежей» в той же постановке s = 1, проверяющий р3 № 2). Ночь и консолидация — свои потоки по ARM."""
    return Net(np.random.default_rng([seed, 4, 4 if arm == "LR90alt" else 3, 1, 90]), 90)


def run_learn(seed, sc, arm, snap, brakes=True):
    """«Обучаемость»: копия снимка (или свежая сеть при snap=None) учит только область 1 (s = 1), память опустошена на входе."""
    t0 = time.time(); D = days(sc)
    if snap is None: net = fresh_learn_net(seed, arm); ev = {}
    else: net = copy_net(snap[0]); ev = learn_entry(arm, net, seed)
    st = new_state(); d0 = diag(net, probe_set(CHILD)); pz = probe(net, seed, D["probe"])
    cur = period(net, st, seed, AID["learn1"], arm, D["area"], AREAS[1], [], 1., brakes)
    return {"arm": arm, "event": ev, "diag0": d0, "probe": pz, "curve": cur, "ret_end": ret(net), "fp": fp(net), "sec": time.time() - t0}


_PROBE = {}
def probe(net, seed, steps):
    """Зонд без переноса (по образцу Lyle и др. §3.1): копия заучивает 512 примеров со случайными метками на кодах 59–62.
    lr 10⁻³ постоянный, без EWC, Adam как есть; замер каждые steps/20 шагов; кривая точности на всех 512."""
    if seed not in _PROBE:
        r = np.random.default_rng([seed, 7]); XY = []
        for i in range(16):
            X, _ = batch(r, [int(c) for c in r.choice(PROBE, 32)]); XY.append((X, r.integers(0, 10, 32)))
        _PROBE[seed] = XY
    XY = _PROBE[seed]; n = copy_net(net); n.mask = n.frozen = None; rs = np.random.default_rng([seed, 7, 1]); ev = max(1, steps // 20)
    def acc(): return float(np.mean([(n.fwd(X)[1].argmax(1) == Y).mean() for X, Y in XY]))
    cur = [acc()]
    for i in range(steps):
        X, Y = XY[int(rs.integers(0, len(XY)))]; n.step(X, Y, ONES, LR)
        if (i + 1) % ev == 0: cur.append(acc())
    return cur


# ---------------------------------------------------------------- задания на сид
def _job(args):
    f, a = args
    return f(*a)


# «Жизнь» целиком (life) или двумя заданиями (lifeA, lifeB): ветви, которые сравниваются парно (способ и его контроль, ветвь и её ссылка),
# — в одном задании; детство каждое задание считает само, отпечатки — запись, а не остановка (р2 № 16; README, сухой прогон).
LIFE_PARTS = {"life": (("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"), ("g_sp_noarea", "base_noarea"),
                       ("R90", "R90alt", "Rsize", "R90slow2", "R90slow4"), True),
              "lifeA": (("a_freeze", "a_grow", "a_dup"), (), ("Rsize",), False),
              "lifeB": (("base", "g_sp", "g_dmg"), ("g_sp_noarea", "base_noarea"), ("R90", "R90alt", "R90slow2", "R90slow4"), True)}


def part_life(seed, sc, procs, part="life"):
    from multiprocessing import Pool
    arms, noar, kinds, dmg = LIFE_PARTS[part]
    D = days(sc); res = {"refs": [], "chains": [], "noarea": []}
    with Pool(procs) as pool:
        child = pool.apply_async(_job, ((run_child, (seed, sc, True)),))
        refs = [pool.apply_async(_job, ((run_ref, (seed, sc, a, H, kind)),)) for a in (1, 2, 3)
                for kind, H in (("R90", 90), ("R90alt", 90), ("Rsize", 90 + 30 * a), ("R90slow2", 90), ("R90slow4", 90)) if kind in kinds]
        if dmg: refs.append(pool.apply_async(_job, ((run_ref, (seed, sc, 1, 90, "R90dmg")),)))
        c = child.get(); snap = c["snaps"]["L3"]
        chains = [pool.apply_async(_job, ((run_chain, (seed, sc, arm, snap)),)) for arm in arms]
        noarea = [pool.apply_async(_job, ((run_noarea, (seed, sc, arm, snap)),)) for arm in noar]
        res["refs"] = [r.get() for r in refs]; res["chains"] = [r.get() for r in chains]; res["noarea"] = [r.get() for r in noarea]
    res["child"] = {k: v for k, v in c.items() if k != "snaps"}; res["child"]["fp"] = {L: fp(n) for L, (n, _) in c["snaps"].items()}
    return res


def part_cause(seed, sc, procs):
    from multiprocessing import Pool
    D = days(sc); res = {}
    with Pool(procs) as pool:
        ch = pool.apply_async(_job, ((run_child, (seed, sc, True)),)); chn = pool.apply_async(_job, ((run_child, (seed, sc, False)),))
        lr = [pool.apply_async(_job, ((run_learn, (seed, sc, name, None, b)),)) for name, b in (("LR90", True), ("LR90nb", False), ("LR90alt", True))]
        c = ch.get(); jobs = [(f"L_base_{L}", c["snaps"][L], True) for L in ("L1", "L2", "L3")]
        jobs += [("L_int1", c["snaps"]["L3"], False)] + [(a, c["snaps"]["L3"], True) for a in ("L_int3", "L_int3_dmg", "L_int3_up", "L_int4", "L_int4_rand", "L_int5")]
        arms = [pool.apply_async(_job, ((run_learn, (seed, sc, name, snap, b)),)) for name, snap, b in jobs]
        cn = chn.get(); arms.append(pool.apply_async(_job, ((run_learn, (seed, sc, "L_int2", cn["snaps"]["L3"], False)),)))
        res["refs"] = [r.get() for r in lr]; res["arms"] = [r.get() for r in arms]
        pz_nb = probe(cn["snaps"]["L3"][0], seed, D["probe"])
    res["child"] = {k: v for k, v in c.items() if k != "snaps"}; res["child"]["fp"] = {L: fp(n) for L, (n, _) in c["snaps"].items()}
    res["child_nb"] = {k: v for k, v in cn.items() if k != "snaps"}; res["child_nb"]["fp"] = {L: fp(n) for L, (n, _) in cn["snaps"].items()}
    res["child_nb"]["probe"] = pz_nb
    return res


def main():
    part, seed, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
    sc = int(sys.argv[4]) if len(sys.argv) > 4 else 1; procs = int(sys.argv[5]) if len(sys.argv) > 5 else 4
    t0 = time.time(); res = part_life(seed, sc, procs, part) if part in LIFE_PARTS else part_cause(seed, sc, procs)
    cpu = next((ln.split(":", 1)[1].strip() for ln in open("/proc/cpuinfo") if ln.startswith("model name")), "?") if os.path.exists("/proc/cpuinfo") else "?"
    res.update(part=part, seed=seed, scale=sc, days=days(sc), areas={str(k): v for k, v in AREAS.items()}, child_tasks=CHILD, repl={str(k): v for k, v in REPL.items()},
               chance=chance(ALL + sum(REPL.values(), [])), chance_ood=chance(ALL + sum(REPL.values(), []), "ood"), names={str(c): TASK_NAMES[c] for c in ALL + sum(REPL.values(), [])}, numpy=np.__version__, cpu=cpu,
               sec=time.time() - t0)
    json.dump(res, open(out, "w"), ensure_ascii=False)
    print(f"{part} сид {seed} масштаб {sc}: {res['sec']:.0f} с")


if __name__ == "__main__":
    main()
