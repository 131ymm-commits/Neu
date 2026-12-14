"""SOCIAL — разговор малышей (слова автора 14.12.2026: «Может какие то механизмы социального взаимодействия моделей маленького Ноя
между собой позволят создавать новые слои ЛЛМ? Тоесть посмотрим может появится новый социальный уровень?»). Разведка, не опыт с вердиктом.
Устройство и ожидания — docs/2026-12-14_kid_social.md.

Два малыша (GRU, те же формулы, что kid/gru.py): A читает цифры a, B — цифры b (от старшей), оба видят код задачи. Ответ требует обоих чисел.
После каждой цифры каждый говорит символ из K (дискретный канал, выбор по своей политике); партнёр слышит его на следующем шаге.
После последней цифры — шаг «дослушать» (цифры нет), затем оба отвечают.
- Ответ учится по правде (кросс-энтропия, BPTT по своей траектории; символы партнёра для него — вход, как цифры).
- Речь — REINFORCE: награда говорящего — log P партнёра на верный ответ минус бегущее среднее по задаче; плюс бонус энтропии.
  Через канал градиент не идёт: каждый малыш учится сам, партнёр для него — часть мира.
Ветви (`ARMS`): talk (канал K символов), clone (то же, но оба малыша — один мозг: общие веса, вход «кто я»; градиенты двух ролей
складываются — как parameter sharing у Foerster и др. 2016 и клональные группы у West и др. 2015), cut (канал перерезан: партнёр всегда «молчит»),
shuffle (слышит речь партнёра из чужого примера той же пачки — те же символы, но не про его числа; контроль Lowe и др. 2019),
solo (один малыш видит обе цифры; H подобран, чтобы параметров было не меньше, чем у пары talk).
После запуска первой волны, по проверке кода агентом: cutq10 (как cut10, но речь не учится — без шума REINFORCE в мозге), cut10_mi и shuffle10_mi
(повтор cut10 и shuffle10: информация речи о своей цифре теперь считается у всех ветвей пары — контроль для talk).
python3 kid/social.py <ветвь> <сид0> <сид1> <out> [шагов]; LAB_PAR — сидов параллельно, SOC_EVERY — шагов между проверками (10 000)."""
import json, os, sys, time
import numpy as np
os.environ.setdefault("KID_TASKS", "matmul"); os.environ.setdefault("KID_LEN", "7")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2  # правда задач (FAM) и порождение примеров (batch) — как у малыша

NAMES = ["(a+b) mod 10", "(a·b) mod 10", "(a−b) mod 10", "a > b", "a ≡ b (mod 9)", "число переносов в a+b, до 9",
         "строка на столбец: Σ aₜ·bₜ mod 10", "2×2: (A·B)[0][0] mod 10"]  # задачи, где нужны оба числа
TASKS = [[n for n, _ in kid2.FAM].index(x) for x in NAMES]
NT, C, D = len(TASKS), 10, 10
ARMS = {"talk10": dict(mode="talk", K=10), "clone10": dict(mode="talk", K=10, clone=1), "talk2": dict(mode="talk", K=2),
        "cut10": dict(mode="cut", K=10), "shuffle10": dict(mode="shuffle", K=10), "solo": dict(mode="solo", K=10),
        # добавлены после запуска первой волны, по проверке кода агентом (docs/2026-12-14_kid_social.md, «Проверка кода»):
        "cutq10": dict(mode="cut", K=10, quiet=1),  # как cut10, но речь не учится: шум REINFORCE не идёт в мозг (S11)
        "cut10_mi": dict(mode="cut", K=10), "shuffle10_mi": dict(mode="shuffle", K=10)}  # повтор cut10 и shuffle10 ради контроля речи (S12)
HP = int(os.environ.get("SOC_H", 64)); LR = 1e-3; BETA = .01; EMA = .99; B = 32; TRAIN_D = 7; OOD_D = 10
sig = lambda x: 1 / (1 + np.exp(-x))


class Kid:
    """GRU как kid/gru.py (те же формулы и порядок ключей), размеры явно; головы: ответ (C классов) и речь (K символов, если K > 0)."""
    def __init__(s, rng, IN, H, K=0):
        g = lambda a, b: rng.normal(0, a ** -.5, (a, b)).astype(np.float32); z = lambda a: np.zeros(a, np.float32)
        s.H, s.K = H, K
        s.p = {"Wz": g(IN, H), "Uz": g(H, H), "bz": z(H), "Wr": g(IN, H), "Ur": g(H, H), "br": z(H), "Wn": g(IN, H), "Un": g(H, H), "bn": z(H),
               "Wo": g(H, C), "bo": z(C)}
        if K: s.p.update(Ws=g(H, K), bs=z(K))
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}; s.t = 0

    def cell(s, x, h):
        p = s.p; z = sig(x @ p["Wz"] + h @ p["Uz"] + p["bz"]); r = sig(x @ p["Wr"] + h @ p["Ur"] + p["br"])
        n = np.tanh(x @ p["Wn"] + (r * h) @ p["Un"] + p["bn"])
        return (1 - z) * n + z * h, (x, h, z, r, n)

    @staticmethod
    def soft(q):
        q = q - q.max(1, keepdims=True); e = np.exp(q); return e / e.sum(1, keepdims=True)

    def speak(s, h): return s.soft(h @ s.p["Ws"] + s.p["bs"])
    def answer(s, h): return s.soft(h @ s.p["Wo"] + s.p["bo"])

    def backward(s, caches, hs, dA, dQ):
        """caches[t] — шаг t; hs[t + 1] — состояние после шага t; dA — dL/d(логиты ответа) после последнего шага; dQ[t] — dL/d(логиты речи) шага t или None."""
        p = s.p; g = {k: np.zeros_like(v) for k, v in p.items()}
        g["Wo"] = hs[-1].T @ dA; g["bo"] = dA.sum(0); dh = dA @ p["Wo"].T
        for t in range(len(caches) - 1, -1, -1):
            if dQ[t] is not None: g["Ws"] += hs[t + 1].T @ dQ[t]; g["bs"] += dQ[t].sum(0); dh = dh + dQ[t] @ p["Ws"].T
            x, h, z, r, n = caches[t]
            dn = dh * (1 - z); dz = dh * (h - n); dhp = dh * z
            dan = dn * (1 - n * n); g["Wn"] += x.T @ dan; g["Un"] += (r * h).T @ dan; g["bn"] += dan.sum(0)
            drh = dan @ p["Un"].T; dr = drh * h; dhp += drh * r
            daz = dz * z * (1 - z); g["Wz"] += x.T @ daz; g["Uz"] += h.T @ daz; g["bz"] += daz.sum(0); dhp += daz @ p["Uz"].T
            dar = dr * r * (1 - r); g["Wr"] += x.T @ dar; g["Ur"] += h.T @ dar; g["br"] += dar.sum(0); dhp += dar @ p["Ur"].T
            dh = dhp
        nrm = np.sqrt(sum((v ** 2).sum() for v in g.values()))
        return {k: v * 5 / nrm for k, v in g.items()} if nrm > 5 else g

    def adam(s, g, lr=LR):
        s.t += 1
        for k in s.p:
            s.m[k] = .9 * s.m[k] + .1 * g[k]; s.v[k] = .999 * s.v[k] + .001 * g[k] ** 2
            s.p[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)


def nparams(IN, H, K): return 3 * (IN * H + H * H + H) + H * C + C + (H * K + K if K else 0)


def pin(K): return D + NT + K + 1 + 1  # вход малыша пары: своя цифра, код задачи, символ партнёра (K + «тишина»), «кто я» (A — 0, B — 1)


def solo_H(K):
    """H одиночки: параметров не меньше, чем у пары talk (два мозга с входом pin(K) и речью K)."""
    pair = 2 * nparams(pin(K), HP, K); h = 1
    while nparams(2 * D + NT, h, 0) < pair: h += 1
    return h


def data(rng, n, nd=None):
    """Как у малыша: kid2.batch (числа до 7 цифр с ведущими нулями; nd — ровно nd цифр). Цифры — от старшей (msb). Возвращает a(T, n), b(T, n), задачу (n,) — номер в TASKS, ответ."""
    ti = rng.integers(0, NT, n); X, Y = kid2.batch(rng, [TASKS[i] for i in ti], nd=nd)
    a = X[::-1, :, :D].argmax(2); b = X[::-1, :, D:2 * D].argmax(2)
    return a, b, ti, Y


def onehot(i, k):
    o = np.zeros((len(i), k), np.float32); o[np.arange(len(i)), i] = 1; return o


def pair_episode(A, Bk, a, b, ti, mode, rng, greedy=False):
    """Разговор: на шаге t каждый читает свою цифру, код задачи и символ партнёра шага t − 1 («тишина» — символ K); затем говорит.
    Шаг T — дослушать (цифры нет). Возвращает траектории обоих, их речь и ответы."""
    T, n = a.shape; K = A.K; task = onehot(ti, NT)
    shift = int(rng.integers(1, n)) if mode == "shuffle" else 0  # чужой пример той же пачки — один на весь разговор
    out = {w: dict(c=[], hs=[np.zeros((n, k.H), np.float32)], Q=[], s=[]) for w, k in (("A", A), ("B", Bk))}
    heardA = heardB = np.full(n, K)
    for t in range(T + 1):
        for w, k, own, heard in (("A", A, a, heardA), ("B", Bk, b, heardB)):
            if mode == "cut": heard = np.full(n, K)
            elif mode == "shuffle": heard = np.roll(heard, shift)
            x = np.concatenate([onehot(own[t], D) if t < T else np.zeros((n, D), np.float32), task, onehot(heard, K + 1), np.full((n, 1), float(w == "B"), np.float32)], 1)
            h, c = k.cell(x, out[w]["hs"][-1]); out[w]["hs"].append(h); out[w]["c"].append(c)
        if t < T:
            for w, k in (("A", A), ("B", Bk)):
                Q = k.speak(out[w]["hs"][-1]); out[w]["Q"].append(Q)
                s = Q.argmax(1) if greedy else (rng.random((n, 1)) > Q.cumsum(1)).sum(1).clip(0, K - 1); out[w]["s"].append(s)
            heardA, heardB = out["B"]["s"][-1], out["A"]["s"][-1]
    for w, k in (("A", A), ("B", Bk)): out[w]["P"] = k.answer(out[w]["hs"][-1])
    return out


def solo_episode(S, a, b, ti):
    T, n = a.shape; task = onehot(ti, NT); hs = [np.zeros((n, S.H), np.float32)]; cs = []
    for t in range(T):
        h, c = S.cell(np.concatenate([onehot(a[t], D), onehot(b[t], D), task], 1), hs[-1]); hs.append(h); cs.append(c)
    return dict(c=cs, hs=hs, P=S.answer(hs[-1]))


def train_step(arm, nets, base, rng, rs):
    a, b, ti, y = data(rng, B); n = len(y); ey = onehot(y, C)
    if arm["mode"] == "solo":
        S = nets["S"]; o = solo_episode(S, a, b, ti); S.adam(S.backward(o["c"], o["hs"], (o["P"] - ey) / n, [None] * len(o["c"])))
        return float((o["P"].argmax(1) == y).mean())
    A, Bk = nets["A"], nets["B"]; o = pair_episode(A, Bk, a, b, ti, arm["mode"], rs)
    lp = {w: np.log(o[w]["P"][np.arange(n), y] + 1e-12) for w in "AB"}; gs = {}
    for w, k, partner in (("A", A, "B"), ("B", Bk, "A")):
        adv = lp[partner] - base[w][ti]  # награда за речь — успех партнёра минус бегущее среднее по задаче
        for j in np.unique(ti): base[w][j] = EMA * base[w][j] + (1 - EMA) * lp[partner][ti == j].mean()
        dQ = []
        if arm.get("quiet"): gs[w] = k.backward(o[w]["c"], o[w]["hs"], (o[w]["P"] - ey) / n, [None] * len(o[w]["c"])); continue
        for Q, s in zip(o[w]["Q"], o[w]["s"]):
            H_ = -(Q * np.log(Q + 1e-12)).sum(1, keepdims=True)
            dQ.append((adv[:, None] * (Q - onehot(s, k.K)) + BETA * Q * (np.log(Q + 1e-12) + H_)) / n)
        dQ.append(None)  # шаг «дослушать» — без речи
        gs[w] = k.backward(o[w]["c"], o[w]["hs"], (o[w]["P"] - ey) / n, dQ)
    if A is Bk: A.adam({key: gs["A"][key] + gs["B"][key] for key in gs["A"]})  # клоны: один мозг, градиенты двух ролей складываются, один шаг
    else: A.adam(gs["A"]); Bk.adam(gs["B"])
    return float(np.mean([(o[w]["P"].argmax(1) == y).mean() for w in "AB"]))


def tests(seed=12345):
    """Мерные наборы: по задаче — длины 1–7 ровно (по 40 примеров) и 10 цифр (200 примеров)."""
    r = np.random.default_rng(seed); out = []
    for i in range(NT):
        ins = []
        for T in range(1, TRAIN_D + 1):
            X, Y = kid2.batch(r, [TASKS[i]] * 40, nd=T); ins.append((X[::-1, :, :D].argmax(2), X[::-1, :, D:2 * D].argmax(2), np.full(40, i), Y))
        X, Y = kid2.batch(r, [TASKS[i]] * 200, nd=OOD_D); out.append((ins, (X[::-1, :, :D].argmax(2), X[::-1, :, D:2 * D].argmax(2), np.full(200, i), Y)))
    return out


def mi_bits(s, d, K):
    """Взаимная информация символа и своей цифры того же шага (биты), по частотам."""
    j = np.zeros((K, D)); np.add.at(j, (s, d), 1); j /= j.sum(); ps, pd = j.sum(1, keepdims=True), j.sum(0, keepdims=True)
    m = j > 0; return float((j[m] * np.log2(j[m] / (ps @ pd)[m])).sum())


def evaluate(arm, nets, T_):
    """По задаче (длины 1–7 вместе; 10 цифр отдельно): точность пары — средняя двух малышей; _A, _B — каждого; _or — «оракул» (верен хоть один).
    Для talk — ещё при перерезанном (_cut) и перемешанном (_shuf) канале на проверке. У всех ветвей пары: mi_A, mi_B — взаимная информация символа
    и своей цифры (биты; речь в режиме своей ветви), code — словарь (символ × своя цифра, счёт; в json — только в последней точке)."""
    res = {}; solo = arm["mode"] == "solo"; extra = arm["mode"] == "talk"; sp = {"A": [], "B": []}; dg = {"A": [], "B": []}
    for ins, oo in T_:
        for part, sets in (("in", ins), ("ood", [oo])):
            for mode, key in [(arm["mode"], part)] + ([("cut", part + "_cut"), ("shuffle", part + "_shuf")] if extra else []):
                c = {"A": 0, "B": 0, "or": 0}; n = 0
                for a, b, ti, y in sets:
                    n += len(y)
                    if solo: c["A"] += int((solo_episode(nets["S"], a, b, ti)["P"].argmax(1) == y).sum()); continue
                    o = pair_episode(nets["A"], nets["B"], a, b, ti, mode, np.random.default_rng(7), greedy=True)
                    okA, okB = o["A"]["P"].argmax(1) == y, o["B"]["P"].argmax(1) == y
                    c["A"] += int(okA.sum()); c["B"] += int(okB.sum()); c["or"] += int((okA | okB).sum())
                    if mode == arm["mode"] and part == "in":  # речь — у всех ветвей пары (контроль S12), в своём режиме
                        for w, own in (("A", a), ("B", b)): sp[w] += list(o[w]["s"]); dg[w] += list(own)
                if solo: res.setdefault(key, []).append(c["A"] / n); continue
                res.setdefault(key, []).append((c["A"] + c["B"]) / 2 / n)
                for w in ("A", "B", "or"): res.setdefault(key + "_" + w, []).append(c[w] / n)
    if not solo:
        for w in "AB":
            res["mi_" + w] = mi_bits(np.concatenate(sp[w]), np.concatenate(dg[w]), nets[w].K)
            j = np.zeros((nets[w].K, D), int); np.add.at(j, (np.concatenate(sp[w]), np.concatenate(dg[w])), 1); res.setdefault("code", {})[w] = j.tolist()  # словарь: символ × своя цифра
    return res


def run(arm_name, seed, steps, out, every=5000):
    arm = ARMS[arm_name]; K = arm["K"]; rng = np.random.default_rng([seed, 1]); rs = np.random.default_rng([seed, 5]); T_ = tests()
    if arm["mode"] == "solo": nets = {"S": Kid(np.random.default_rng([seed, 4]), 2 * D + NT, solo_H(K))}
    elif arm.get("clone"): k = Kid(np.random.default_rng([seed, 2]), pin(K), HP, K); nets = {"A": k, "B": k}
    else: nets = {"A": Kid(np.random.default_rng([seed, 2]), pin(K), HP, K), "B": Kid(np.random.default_rng([seed, 3]), pin(K), HP, K)}
    base = {w: np.zeros(NT) for w in "AB"}; curve = []; t0 = time.time(); acc = []
    for step in range(1, steps + 1):
        acc.append(train_step(arm, nets, base, rng, rs))
        if step % every == 0 or step == steps:
            ev = evaluate(arm, nets, T_); rec = {"step": step, "train_acc": float(np.mean(acc[-every:])), "sec": round(time.time() - t0, 1), **ev}
            curve.append(rec); print(arm_name, seed, step, f"in {np.mean(ev['in']):.3f} ood {np.mean(ev['ood']):.3f}" +
                                      (f" cut {np.mean(ev['in_cut']):.3f} shuf {np.mean(ev['in_shuf']):.3f} mi {ev.get('mi_A', 0):.2f}" if "in_cut" in ev else ""), flush=True)
    for c in curve[:-1]: c.pop("code", None)  # словарь речи — только в последней точке
    info = {"arm": arm_name, **arm, "seed": seed, "steps": steps, "H_pair": HP, "H_solo": solo_H(K) if arm["mode"] == "solo" else None,
            "params": nparams(2 * D + NT, solo_H(K), 0) if arm["mode"] == "solo" else (1 if arm.get("clone") else 2) * nparams(pin(K), HP, K), "tasks": NAMES, "curve": curve}
    json.dump(info, open(os.path.join(out, f"{arm_name}_s{seed}.json"), "w"), ensure_ascii=False)
    return info


if __name__ == "__main__":
    arm, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; steps = int(sys.argv[5]) if len(sys.argv) > 5 else 60000
    os.makedirs(out, exist_ok=True); par = int(os.environ.get("LAB_PAR", 1)); seeds = list(range(s0, s1 + 1)); every = int(os.environ.get("SOC_EVERY", 10000))
    if par > 1:
        from multiprocessing import Pool
        with Pool(par) as pool: pool.starmap(run, [(arm, s, steps, out, every) for s in seeds])
    else:
        for s in seeds: run(arm, s, steps, out, every)
