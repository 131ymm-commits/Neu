"""REG32-01 (замысел 16.12.2026): учится ли задача 32 школы Ноя «цифра a в разряде (b mod 7)» у отдельной GRU и помогают ли
головы регистра (поиск апгрейдов 16.12, № 43 и № 43b; диагностика — docs/upgrades/2026-12-16.md, «Итог диагностики задачи 32»).
План — experiments/2026-12-16_REG32-01/README.md. Разведка до регистрации; запуск — на раннере (gha_par), не в сессии.

Одна задача, свежая GRU (H 210, как мозг школы), чтение от старшей цифры (msb, как у малыша), длины обучения 1–7 (как kid2.batch:
длина T равновероятна 1–7, числа a и b — от 0 до 10^T − 1, с ведущими нулями). Правда — функция школы (kid/subjects.py).
Ветви (одна инициализация общих весов и одни числа обучения у всех ветвей одного сида — парный план):
  base     — только ответ задачи в конце (выход Wo из h_T, как у малыша);
  reg      — + 7 голов регистра: после каждой прочитанной цифры голова k учит цифру k (от младшей) уже прочитанной части a, k = 0…6;
             в конце числа головы требуют ровно то, что нужно задаче: 7 младших цифр a;
  regshuf  — контроль: те же головы и тот же вес, метки — от другого примера той же пачки (одна перестановка на пачку и шаг);
  regb     — reg + голова «прочитанная часть b по модулю 7» (№ 43b, добавлена после диагностики: b mod 7 в h_T не читался);
  base2    — то же, что base: опора для ветвей шагов на второй машине (пары сида — на одной машине, ERRORS № 406) и повтор base между машинами;
  think    — № 49, «шаг на размышление»: THINK пустых шагов (нулевой вход) после числа, ответ — после них. Довод (не проверен):
             без конца числа ответ должен быть готов на каждом шаге, а за один шаг GRU надо и досчитать b mod 7, и выбрать по нему разряд;
  thinkpre — контроль к think: те же пустые шаги перед числом (столько же шагов GRU, но после числа — ни одного).
Головы есть только при обучении: ответ берётся тем же линейным выходом из h_T, что у малыша (gru.py), телефон не меняется.
Вес голов: каждая голова на каждом шаге — λ / (число голов · T) от веса примера, то есть все головы вместе весят λ, как `steps`.

python3 kid/reg32.py <out> --arm reg --seeds 90-99 --steps N [--lam 0.3] [--H 210] [--par 4]
python3 kid/reg32.py --selftest"""
import argparse, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2, subjects
from gru import GRU, sig

TASK = "цифра a в разряде (b mod 7)"
FN = next(f for nm, f in subjects.tasks(1) if nm == TASK)  # правда — та же функция, что в школе
ARMS = {"base": "", "reg": "a", "regshuf": "a", "regb": "ab", "base2": "", "think": "", "thinkpre": ""}
PAUSE = {"think": "post", "thinkpre": "pre"}  # где пустые шаги
THINK = 1  # число пустых шагов (№ 49; довод: для выбора разряда хватает одного шага после числа)
TRAIN_D, B = 7, 32
LENS = (1, 2, 3, 4, 5, 6, 7, 10, 13)  # 10 и 13 — вне обучения
CURVE = (5, 7, 10)
NTEST, NPROBE = 1000, 6000  # мерные наборы на длину; пробник: 4000 обучение + 2000 проверка (как kid/probe32.py)
LAM = 1.0  # пробник: λ на признак, как kid/probe32.py
_LAST = {}  # (ветвь, сид) → сеть после run(): только для самопроверки


def setup(H):  # одна задача: вход — 10 цифр a и 10 цифр b, кода задачи нет; ответ 0–9
    kid2.IN, kid2.H, kid2.C = 20, H, 10


def numbers(rng, n, nd=None):
    T = nd or int(rng.integers(1, TRAIN_D + 1)); lo = 10 ** (T - 1) if nd else 0
    return T, rng.integers(lo, 10 ** T, n), rng.integers(lo, 10 ** T, n)


def encode(a, b, T):
    """X[T, n, 20] в порядке чтения msb: шаг t — цифра при 10^(T−1−t) (как kid2.batch от младшей, затем разворот, как kid2.orient)."""
    n = len(a); X = np.zeros((T, n, 20), np.float32)
    for t in range(T):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1; X[t, np.arange(n), 10 + (b // 10 ** t) % 10] = 1
    return np.ascontiguousarray(X[::-1])


def pad(arm, X):
    """Шаги на размышление: THINK пустых шагов (нулевой вход — у цифр вход всегда с двумя единицами) после числа (think) или перед ним (thinkpre)."""
    w = PAUSE.get(arm)
    if not w or not THINK: return X
    Z = np.zeros((THINK,) + X.shape[1:], X.dtype)
    return np.ascontiguousarray(np.concatenate([X, Z] if w == "post" else [Z, X]))


def truth(a, b):
    return np.array([FN(int(x), int(y)) for x, y in zip(a, b)], np.int64)


def head_targets(a, b, T, heads):
    """Метки голов на шагах t = 0…T−1 (msb): прочитана часть a // 10^(T−1−t). Голова k — её цифра k (от младшей; за пределами
    прочитанного — 0); голова b — прочитанная часть b по модулю 7. Возвращает {"a": [T, n, 7], "b": [T, n]}."""
    out = {}
    pa = np.stack([a // 10 ** (T - 1 - t) for t in range(T)]); pb = np.stack([b // 10 ** (T - 1 - t) for t in range(T)])
    if "a" in heads: out["a"] = np.stack([(pa // 10 ** k) % 10 for k in range(7)], 2).astype(np.int64)
    if "b" in heads: out["b"] = (pb % 7).astype(np.int64)
    return out


class RegGRU(GRU):
    """GRU малыша (kid/gru.py: тот же fwd и тот же расчёт градиента) + линейные головы на состоянии после каждого шага.
    Общие веса берутся первыми из того же потока, что у GRU(rng), — у base и у ветвей с головами они одинаковы."""
    def __init__(s, rng, heads, lam):
        super().__init__(rng); H = kid2.H; s.heads, s.lam, s.tgt = heads, lam, None
        g = lambda a, b: rng.normal(0, a ** -.5, (a, b)).astype(np.float32)
        if "a" in heads: s.p["Ra"] = g(H, 70); s.p["ra"] = np.zeros(70, np.float32)
        if "b" in heads: s.p["Rb"] = g(H, 7); s.p["rb"] = np.zeros(7, np.float32)
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}

    def _head(s, hh, t, n_, w, T_, g):
        """Вклад голов на состоянии hh (после шага t): градиенты голов в g; возвращает добавку к dh."""
        nh = (7 if "a" in s.heads else 0) + (1 if "b" in s.heads else 0); c = s.lam * w / (n_ * T_ * nh); dh = 0
        if "a" in s.heads:
            Z = (hh @ s.p["Ra"] + s.p["ra"]).reshape(n_, 7, 10); Z -= Z.max(2, keepdims=True); Q = np.exp(Z); Q /= Q.sum(2, keepdims=True)
            Q[np.arange(n_)[:, None], np.arange(7)[None, :], s.tgt["a"][t]] -= 1; Q = (Q * c[:, None, None]).reshape(n_, 70)
            g["Ra"] += hh.T @ Q; g["ra"] += Q.sum(0); dh = dh + Q @ s.p["Ra"].T
        if "b" in s.heads:
            Z = hh @ s.p["Rb"] + s.p["rb"]; Z -= Z.max(1, keepdims=True); Q = np.exp(Z); Q /= Q.sum(1, keepdims=True)
            Q[np.arange(n_), s.tgt["b"][t]] -= 1; Q *= c[:, None]
            g["Rb"] += hh.T @ Q; g["rb"] += Q.sum(0); dh = dh + Q @ s.p["Rb"].T
        return dh

    def grads(s, X, Y, w):
        """Копия GRU.grads (kid/gru.py) без `steps` + головы на h_{t+1} при t = 0…T−1 (на последнем шаге — h_T)."""
        (cache, hT), P = s.fwd(X); p = s.p; n_ = len(Y); d = P.copy(); d[np.arange(n_), Y] -= 1; d *= (w / n_)[:, None]
        g = {k: np.zeros_like(v) for k, v in p.items()}; g["Wo"] = hT.T @ d; g["bo"] = d.sum(0); dh = d @ p["Wo"].T
        T_ = len(cache)
        for t in range(T_ - 1, -1, -1):
            x, h, z, r, n = cache[t]
            if s.heads and s.lam:
                dh = dh + s._head(hT if t == T_ - 1 else cache[t + 1][1], t, n_, w, T_, g)
            dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
            dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
            drh = dan @ p["Un"].T; dr = drh * h; dhp += drh * r
            daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp += daz @ p["Uz"].T
            dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp += dar @ p["Ur"].T
            dh = dhp
        nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
        if nrm > 5: g = {k: v * 5 / nrm for k, v in g.items()}
        return g, P

    def head_acc(s, X, a, b):
        """Точность голов на состоянии h_T (конец числа): по разрядам 0–6 и b mod 7."""
        (cache, hT), _ = s.fwd(X); T = X.shape[0]; tg = head_targets(a, b, T, s.heads); out = {}
        if "a" in s.heads:
            Z = (hT @ s.p["Ra"] + s.p["ra"]).reshape(len(a), 7, 10)
            out.update({f"a{k}": float((Z[:, k].argmax(1) == tg["a"][T - 1][:, k]).mean()) for k in range(7)})
        if "b" in s.heads: out["bmod7"] = float(((hT @ s.p["Rb"] + s.p["rb"]).argmax(1) == tg["b"][T - 1]).mean())
        return out


def ridge_probe(Htr, ytr, Hte, yte, C):
    mu, sd = Htr.mean(0), Htr.std(0) + 1e-6; A = (Htr - mu) / sd; B = (Hte - mu) / sd
    Y = np.eye(C)[ytr]; W = np.linalg.solve(A.T @ A + LAM * len(A) * np.eye(A.shape[1]) / A.shape[1], A.T @ Y)
    acc = float(((B @ W).argmax(1) == yte).mean()); major = float(np.bincount(yte, minlength=C).max() / len(yte))
    return {"acc": round(acc, 4), "major": round(major, 4)}


def tests():  # мерные наборы не зависят от сида и ветви: зерно 3240, ровно L цифр
    r = np.random.default_rng(3240); out = {}
    for L in LENS:
        _, a, b = numbers(r, NTEST, nd=L); out[L] = (encode(a, b, L), truth(a, b), a, b)
    return out


def probe_set():  # пробник: длина 7, зерно 3241
    r = np.random.default_rng(3241); _, a, b = numbers(r, NPROBE, nd=7); return encode(a, b, 7), a, b


def probe(net, P):
    X, a, b = P; (_, hT), _ = net.fwd(X); tr, te = slice(0, 4000), slice(4000, NPROBE); out = {}
    for k in range(7):
        y = ((a // 10 ** k) % 10).astype(np.int64); out[f"a{k}"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 10)
    y = (b % 7).astype(np.int64); out["bmod7"] = ridge_probe(hT[tr], y[tr], hT[te], y[te], 7)
    return out


def acc(net, X, Y):
    return float((net.fwd(X)[1].argmax(1) == Y).mean())


def make_net(arm, seed, lam):
    ri = np.random.default_rng([seed, 32])  # инициализация: общие веса одни у всех ветвей сида
    if not ARMS[arm]: return GRU(ri)  # base, base2, think, thinkpre — та же GRU малыша, те же веса
    assert arm not in PAUSE, "головы и пустые шаги в одной ветви не встречаются (головы ставятся на каждом шаге числа)"
    return RegGRU(ri, ARMS[arm], lam)


def run(job):
    arm, seed, steps, lam, H, out = job
    path = os.path.join(out, f"{arm}_s{seed}.json")
    if os.path.exists(path): return json.load(open(path))
    setup(H); t0 = time.time(); net = make_net(arm, seed, lam)
    rng = np.random.default_rng([seed, 32, 1])   # числа обучения: одни у всех ветвей сида
    rp = np.random.default_rng([seed, 32, 2])    # только перестановки regshuf; поток чисел не трогает
    TS = tests(); curve = []; dhash = 0; lens = [0] * (TRAIN_D + 1); match = []
    ihash = round(float(sum(np.abs(net.p[k].astype(np.float64)).sum() for k in GRU.K)), 6)  # общие веса до обучения
    for it in range(1, steps + 1):
        T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)
        if it == 1: zrows, T0 = [int(t) for t in range(X.shape[0]) if not X[t].any()], T  # где пустые шаги и длина первой пачки (самопроверка)
        dhash = (dhash * 1000003 + int(a.sum()) * 7919 + int(b.sum()) * 31 + T) % (2 ** 61 - 1)  # поток чисел обучения
        lens[T] += 1
        if ARMS[arm]:
            tg = head_targets(a, b, T, ARMS[arm])
            if arm == "regshuf":
                pm = rp.permutation(B); tg = {k: v[:, pm] for k, v in tg.items()}
            if it <= 200:  # доля примеров, чьи метки голов на всех шагах — свои (reg: 1; regshuf: около 1/32)
                own = head_targets(a, b, T, ARMS[arm]); match.append(float(np.mean(np.all(np.stack([np.all((tg[k] == own[k]).reshape(T, B, -1), (0, 2)) for k in tg]), 0))))
            net.tgt = tg
        lr = 1e-3 if it <= .7 * steps else 3e-4
        net.step(X, Y, np.ones(B, np.float32), lr)
        if ARMS[arm]: net.tgt = None
        if it % max(1, steps // 20) == 0:
            curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})
    PS = probe_set()
    res = dict(arm=arm, seed=seed, steps=steps, lam=lam if ARMS[arm] else 0., H=H, task=TASK, think=THINK if arm in PAUSE else 0, zero_rows=zrows, T_first=int(T0),
               final={f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS},
               guess={f"guess{L}": float(np.bincount(TS[L][1], minlength=10).max() / NTEST) for L in LENS},
               probe=probe(net, (pad(arm, PS[0]), PS[1], PS[2])), curve=curve, data_hash=dhash, init_hash=ihash, len_hist=lens[1:], **({"tgt_own": round(float(np.mean(match)), 4)} if match else {}), seconds=round(time.time() - t0, 1))
    if ARMS[arm]: res["heads"] = net.head_acc(*[TS[7][i] for i in (0, 2, 3)])
    _LAST[(arm, seed)] = net
    json.dump(res, open(path, "w"))
    return res


def selftest():
    ok = []; rng = np.random.default_rng(0); setup(12)
    # 1. вход и правда: цифры a и b читаются от старшей; ответ — функция школы и прямой счёт по строке
    T, a, b = numbers(rng, 200); X = encode(a, b, T)
    da = sum(X[t].reshape(-1, 20)[:, :10].argmax(1).astype(np.int64) * 10 ** (T - 1 - t) for t in range(T))
    db = sum(X[t].reshape(-1, 20)[:, 10:].argmax(1).astype(np.int64) * 10 ** (T - 1 - t) for t in range(T))
    ok.append(("вход: шаг 0 — старшая цифра, a и b восстанавливаются", np.array_equal(da, a) and np.array_equal(db, b)))
    _, a7, b7 = numbers(rng, 500, nd=7)
    ok.append(("правда = цифра a в разряде (b mod 7) по строке", all(int(y) == int(str(x).zfill(8)[::-1][z % 7]) for x, z, y in zip(a7, b7, truth(a7, b7)))))
    ok.append(("правда — та же функция, что задача 32 школы", subjects.tasks(1)[3][0] == TASK and subjects.first_code(1) + 3 == 32))
    # 2. метки голов: по строке прочитанной части
    T, a, b = 5, *numbers(rng, 50, nd=5)[1:]; tg = head_targets(a, b, T, "ab")
    def ref(x, t, k): s_ = str(x).zfill(T)[:t + 1]; return int(s_[::-1][k]) if k < len(s_) else 0
    ok.append(("головы a: цифра k прочитанной части (за её пределами — 0)", all(tg["a"][t][i, k] == ref(a[i], t, k) for t in range(T) for i in range(50) for k in range(7))))
    ok.append(("голова b: прочитанная часть b по модулю 7", all(tg["b"][t][i] == int(str(b[i]).zfill(T)[:t + 1]) % 7 for t in range(T) for i in range(50))))
    ok.append(("в конце числа головы a = 7 младших цифр a", np.array_equal(tg["a"][T - 1], np.stack([(a // 10 ** k) % 10 for k in range(7)], 1))))
    # 3. градиент голов и сети — численно (float64), вход 20, H 6, длина 3
    setup(6); net = RegGRU(np.random.default_rng(1), "ab", .7); net.p = {k: v.astype(np.float64) for k, v in net.p.items()}
    T, a, b = 3, *numbers(np.random.default_rng(2), 4, nd=3)[1:]; X = encode(a, b, T).astype(np.float64); Y = truth(a, b); w = np.array([1., .5, 2., 1.])
    net.tgt = head_targets(a, b, T, "ab")
    def loss():
        (cache, hT), P = net.fwd(X); L = -(w * np.log(P[np.arange(4), Y])).sum() / 4; c = net.lam * w / (4 * T * 8)
        for t in range(T):
            hh = hT if t == T - 1 else cache[t + 1][1]
            Z = (hh @ net.p["Ra"] + net.p["ra"]).reshape(4, 7, 10); Z = Z - Z.max(2, keepdims=True); lp = Z - np.log(np.exp(Z).sum(2, keepdims=True))
            L -= (c[:, None] * lp[np.arange(4)[:, None], np.arange(7)[None, :], net.tgt["a"][t]]).sum()
            Z = hh @ net.p["Rb"] + net.p["rb"]; Z = Z - Z.max(1, keepdims=True); lp = Z - np.log(np.exp(Z).sum(1, keepdims=True))
            L -= (c * lp[np.arange(4), net.tgt["b"][t]]).sum()
        return L
    g, _ = net.grads(X, Y, w); nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
    assert nrm < 5, "проверка градиента — без обрезки нормы"
    errs = []
    for k in ("Ra", "ra", "Rb", "rb", "Wz", "Uz", "Un", "Wo", "br"):
        for idx in [tuple(np.random.default_rng(len(k)).integers(0, s_) for s_ in net.p[k].shape) for _ in range(3)]:
            e = 1e-6; v0 = net.p[k][idx]; net.p[k][idx] = v0 + e; lp_ = loss(); net.p[k][idx] = v0 - e; lm = loss(); net.p[k][idx] = v0
            errs.append(abs((lp_ - lm) / (2 * e) - g[k][idx]) / max(1e-8, abs(g[k][idx]) + abs((lp_ - lm) / (2 * e))))
    ok.append((f"градиент = численный (головы a и b, общие веса), наибольшая отн. ошибка {max(errs):.1e} < 1e-5", max(errs) < 1e-5))
    # 4. λ = 0 и base: ровно GRU малыша (те же общие веса, тот же градиент)
    setup(12); g0 = GRU(np.random.default_rng([5, 32])); r0 = RegGRU(np.random.default_rng([5, 32]), "ab", 0.)
    ok.append(("общие веса RegGRU = GRU того же потока", all(np.array_equal(g0.p[k], r0.p[k]) for k in g0.p)))
    T, a, b = numbers(np.random.default_rng(6), 16, nd=4); X = encode(a, b, T); Y = truth(a, b); r0.tgt = head_targets(a, b, T, "ab")
    ga, _ = g0.grads(X, Y, np.ones(16, np.float32)); gb, _ = r0.grads(X, Y, np.ones(16, np.float32))
    ok.append(("при λ = 0 градиент общих весов = GRU.grads, головы — 0", all(np.array_equal(ga[k], gb[k]) for k in ga) and all(not gb[k].any() for k in ("Ra", "ra", "Rb", "rb"))))
    ga, _ = g0.grads(X, Y, np.full(16, 1e3, np.float32)); gb, _ = r0.grads(X, Y, np.full(16, 1e3, np.float32))
    ok.append(("обрезка нормы — как у GRU малыша (норма 5; большой вес примеров)", abs(np.sqrt(sum((v.astype(np.float64) ** 2).sum() for v in gb.values())) - 5) < 1e-3 and all(np.array_equal(ga[k], gb[k]) for k in ga)))
    T, a, b = numbers(np.random.default_rng(12), 300, nd=7); X = encode(a, b, T); ha = r0.head_acc(X, a, b); (_, hT), _ = r0.fwd(X)
    Za = (hT @ r0.p["Ra"] + r0.p["ra"]).reshape(300, 7, 10).argmax(2); Zb = (hT @ r0.p["Rb"] + r0.p["rb"]).argmax(1)
    href = {**{f"a{k}": float(np.mean([Za[i, k] == int(str(a[i]).zfill(7)[::-1][k]) for i in range(300)])) for k in range(7)}, "bmod7": float(np.mean(Zb == b % 7))}
    ok.append(("точность голов = прямой счёт по строке (разряд k, b mod 7)", ha == href and len(set(ha.values())) > 2))
    # 5. парный план: у всех ветвей сида одни числа обучения; перестановка regshuf — из своего потока
    out = os.path.join(os.environ.get("TMPDIR", "/tmp"), f"reg32_selftest_{os.getpid()}"); os.makedirs(out, exist_ok=True)
    R = {arm: run((arm, 3, 40, .3, 12, out)) for arm in ARMS}
    ok.append(("все ветви: json с полями final, guess, probe, curve", all(set(r) >= {"final", "guess", "probe", "curve"} for r in R.values())))
    ok.append(("ветви с головами пишут точность голов; base, base2, think, thinkpre — нет", all(("heads" in R[a_]) == bool(ARMS[a_]) for a_ in ARMS) and "bmod7" in R["regb"]["heads"] and "bmod7" not in R["reg"]["heads"]
               and [a_ for a_ in ARMS if "heads" in R[a_]] == ["reg", "regshuf", "regb"]))
    ok.append(("угадывание одно у всех ветвей (мерные наборы не зависят от сида и ветви)", len({json.dumps(r["guess"], sort_keys=True) for r in R.values()}) == 1))
    TSr = tests(); gref = {f"guess{L}": max(np.sum(TSr[L][1] == c_) for c_ in range(10)) / NTEST for L in LENS}
    ok.append(("угадывание = доля самого частого ответа мерного набора (счёт мимо bincount)", all(abs(R["base"]["guess"][k] - v) < 1e-12 for k, v in gref.items())))
    ok.append(("длины обучения — все 1–7 и только они (гистограмма из run)", all(len(r["len_hist"]) == TRAIN_D and all(c_ > 0 for c_ in r["len_hist"]) and sum(r["len_hist"]) == 40 for r in R.values())))
    ok.append(("метки голов: reg — свои у всех, regshuf — у немногих (< 0,3; из run)", R["reg"]["tgt_own"] == 1.0 and R["regb"]["tgt_own"] == 1.0 and R["regshuf"]["tgt_own"] < .3))
    ok.append(("парный план: поток чисел обучения и общие веса до обучения одни у всех ветвей сида (хеши из run)",
               len({r["data_hash"] for r in R.values()}) == 1 and len({r["init_hash"] for r in R.values()}) == 1))
    R4 = run(("base", 4, 40, .3, 12, out))
    ok.append(("другой сид — другой поток чисел и другие веса", R4["data_hash"] != R["base"]["data_hash"] and R4["init_hash"] != R["base"]["init_hash"]))
    T, a, b = numbers(np.random.default_rng(8), B, nd=6); tg = head_targets(a, b, T, "a"); pm = np.random.default_rng(9).permutation(B)
    sh = tg["a"][:, pm]
    ok.append(("regshuf: метки — те же, переставлены между примерами (по шагам — одна перестановка)", all(sorted(map(tuple, sh[t])) == sorted(map(tuple, tg["a"][t])) for t in range(T)) and not np.array_equal(sh, tg["a"])))
    # 6. пробник: = kid/probe32.ridge_probe; явный регистр читается, шум — нет
    r2 = np.random.default_rng(4); Htr = r2.normal(0, 1, (300, 6)) + 2; Hte = r2.normal(0, 1, (200, 6)) - 1
    ytr = (Htr[:, 0] > 2).astype(int) + 2 * (Htr[:, 1] > 2); yte = r2.integers(0, 4, 200)
    import importlib.util
    spec = importlib.util.spec_from_file_location("probe32_ref", os.path.join(os.path.dirname(os.path.abspath(__file__)), "probe32.py"))
    src = open(spec.origin).read(); i0 = src.index("def ridge_probe"); i1 = src.index("\ndef ", i0 + 1); ns = {"np": np, "LAM": 1.0}
    exec(src[i0:i1], ns)
    import inspect
    ok.append(("ridge_probe = kid/probe32.ridge_probe (тот же текст функции и то же число, λ = 1)", src[i0:i1].strip() == inspect.getsource(ridge_probe).strip() and ridge_probe(Htr, ytr, Hte, yte, 4) == ns["ridge_probe"](Htr, ytr, Hte, yte, 4)))
    class Reg:
        def fwd(s, X):
            T = X.shape[0]; a = sum(X[t, :, :10].argmax(1).astype(np.int64) * 10 ** (T - 1 - t) for t in range(T))
            b = sum(X[t, :, 10:20].argmax(1).astype(np.int64) * 10 ** (T - 1 - t) for t in range(T))
            h = np.concatenate([np.eye(10)[(a // 10 ** k) % 10] for k in range(7)] + [np.eye(7)[b % 7]], 1); return ([], h), None
    class Noise:
        def fwd(s, X): return ([], np.random.default_rng(3).normal(0, 1, (X.shape[1], 40))), None
    pr = probe(Reg(), probe_set()); pn = probe(Noise(), probe_set())
    ok.append(("пробник читает явный регистр (разряды 0–6 и b mod 7) ≥ 0,95", all(v["acc"] >= .95 for v in pr.values())))
    ok.append(("пробник не читает шум: ≤ частый класс + 0,05", all(v["acc"] <= v["major"] + .05 for v in pn.values())))
    # 7. шаги на размышление (№ 49): think — пустые шаги после числа, thinkpre — перед; base2 — копия base
    global THINK
    ok.append(("THINK = 1 (README §3), PAUSE: think после, thinkpre перед", THINK == 1 and PAUSE == {"think": "post", "thinkpre": "pre"}))
    T, a, b = numbers(np.random.default_rng(13), 5, nd=4); X = encode(a, b, T); Xp, Xq = pad("think", X), pad("thinkpre", X)
    ok.append(("pad: think — THINK нулевых шагов после цифр, thinkpre — перед; цифры те же; у прочих ветвей вход не меняется",
               Xp.shape[0] == T + THINK and Xq.shape[0] == T + THINK and np.array_equal(Xp[:T], X) and np.array_equal(Xq[THINK:], X)
               and not Xp[T:].any() and not Xq[:THINK].any() and all(np.array_equal(pad(a_, X), X) and pad(a_, X).shape == X.shape for a_ in ARMS if a_ not in PAUSE)))
    ok.append(("пустые шаги в обучении (из run): think — после числа, thinkpre — перед, у прочих — нет",
               R["think"]["zero_rows"] == list(range(R["think"]["T_first"], R["think"]["T_first"] + THINK)) and R["thinkpre"]["zero_rows"] == list(range(THINK))
               and all(R[a_]["zero_rows"] == [] for a_ in ARMS if a_ not in PAUSE) and len({R[a_]["T_first"] for a_ in ARMS}) == 1))
    ok.append(("λ в json: у ветвей с головами — 0,3, у прочих — 0; think пишет THINK", all(R[a_]["lam"] == (.3 if ARMS[a_] else 0.) for a_ in ARMS)
               and R["think"]["think"] == THINK and R["thinkpre"]["think"] == THINK and R["base"]["think"] == 0))
    same = lambda x, y: all(json.dumps(x[k], sort_keys=True) == json.dumps(y[k], sort_keys=True) for k in ("final", "curve", "probe", "data_hash", "init_hash"))
    ok.append(("base2 = base бит в бит на одной машине (ответы, кривая, пробник, хеши)", same(R["base2"], R["base"])))
    ok.append(("think и thinkpre не равны base (пустой шаг меняет обучение)", not same(R["think"], R["base"]) and not same(R["thinkpre"], R["base"]) and not same(R["think"], R["thinkpre"])))
    nt = _LAST[("think", 3)]; X7, Y7, a7_, b7_ = TS7 = tests()[7]
    Pp = nt.fwd(pad("think", X7))[1]; Pn = nt.fwd(X7)[1]
    ok.append(("think: итог и последняя точка кривой — по входу с пустым шагом (пересчёт сетью из run; без шага ответы другие)",
               abs(float((Pp.argmax(1) == Y7).mean()) - R["think"]["final"]["acc7"]) < 1e-12 and R["think"]["curve"][-1]["acc7"] == R["think"]["final"]["acc7"]
               and not np.array_equal(Pp, Pn)))
    PSr = probe_set(); pr_t = probe(nt, (pad("think", PSr[0]), PSr[1], PSr[2]))
    ok.append(("think: пробник — по состоянию после пустого шага (пересчёт = json)", json.dumps(pr_t, sort_keys=True) == json.dumps(R["think"]["probe"], sort_keys=True)))
    out0 = out + "_t0"; os.makedirs(out0, exist_ok=True); T_save = THINK; THINK = 0
    try: R0 = {a_: run((a_, 3, 40, .3, 12, out0)) for a_ in ("think", "thinkpre")}
    finally: THINK = T_save
    ok.append(("при THINK = 0 think и thinkpre = base бит в бит (пустые шаги — единственное отличие)", same(R0["think"], R["base"]) and same(R0["thinkpre"], R["base"])))
    P_save = dict(PAUSE); PAUSE["reg"] = "post"
    try: make_net("reg", 3, .3); mix = False
    except AssertionError: mix = True
    finally: PAUSE.clear(); PAUSE.update(P_save)
    ok.append(("головы с пустыми шагами в одной ветви — отказ", mix))
    for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
    print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); return all(v for _, v in ok)


def main():
    if sys.argv[1:2] == ["--selftest"]: sys.exit(0 if selftest() else 1)
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--arm", required=True, choices=list(ARMS))
    ap.add_argument("--seeds", default="90-99"); ap.add_argument("--steps", type=int, required=True); ap.add_argument("--lam", type=float, default=.3)
    ap.add_argument("--H", type=int, default=210); ap.add_argument("--par", type=int, default=1); A = ap.parse_args()
    lo, hi = map(int, A.seeds.split("-")); os.makedirs(A.out, exist_ok=True)
    jobs = [(A.arm, s, A.steps, A.lam, A.H, A.out) for s in range(lo, hi + 1)]
    if A.par > 1:
        from multiprocessing import get_context
        with get_context("spawn").Pool(A.par) as pool: R = pool.map(run, jobs)
    else: R = [run(j) for j in jobs]
    for r in R: print(f"{r['arm']} s{r['seed']}: 1–7 " + " ".join(f"{r['final'][f'acc{L}']:.2f}" for L in range(1, 8)) + f"; 10 {r['final']['acc10']:.2f}; {r['seconds']} с")


if __name__ == "__main__":
    main()
