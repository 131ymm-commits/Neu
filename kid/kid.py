"""Ной-малыш: нейросеть, которую растят день за днём. Разработка, не опыт с вердиктом (PREREG нет).

Мир — семейства задач с правдой от кода. Новое семейство открывается, когда освоено текущее.
Две копии с одного старта и одним бюджетом примеров:
  kid  — «чувства»: дофамин (ошибка ожидания), боль (уверенная ошибка), любопытство (выбор задач по незнанию),
         усталость (шаг падает к вечеру), настроение; сон — повтор памяти: больше удач с дофамином, меньше ошибок (решение автора 12.12.2026) + закрепление (EWC);
  twin — контроль: те же примеры дня, без модуляции, без сна; ночной бюджет — свежие примеры текущего урока.
Каждый день по каждому семейству: незнание (1 − точность), самообман (уверенность − точность, если больше нуля),
точность вне обучающего диапазона чисел, забывание (лучшая прошлая точность − нынешняя).
Состояние продолжается между запусками: kid/state/.
"""
import json, os, sys, time
import numpy as np

BITS = 12; TRAIN_MAX = 512; OOD_MAX = 4096
FAM = [  # имя, правда от кода (a, b) -> класс 0..9
    ("чётность a", lambda a, b: a % 2),
    ("a > b", lambda a, b: int(a > b)),
    ("a mod 3", lambda a, b: a % 3),
    ("(a+b) mod 10", lambda a, b: (a + b) % 10),
    ("число единиц в a, до 9", lambda a, b: min(9, bin(a).count("1"))),
    ("a простое", lambda a, b: int(a > 1 and all(a % d for d in range(2, int(a ** .5) + 1)))),
    ("(a·b) mod 10", lambda a, b: (a * b) % 10),
    ("чётность числа единиц в a xor b", lambda a, b: bin(a ^ b).count("1") % 2),
]
F = len(FAM); IN = 2 * BITS + F; H = 256; C = 10
DAY = int(os.environ.get("KID_DAY", 20000)); NIGHT = DAY; BATCH = 32; MASTER = 0.9; MAXDAYS_PER_STAGE = 15


def enc(a, b, f):
    x = np.zeros(IN, np.float32)
    for i in range(BITS):
        x[i] = (a >> i) & 1; x[BITS + i] = (b >> i) & 1
    x[2 * BITS + f] = 1
    return x


def sample(rng, f, n, lo=0, hi=TRAIN_MAX):
    a = rng.integers(lo, hi, n); b = rng.integers(lo, hi, n)
    if f == 5:  # простые редки: половина выборки — простые
        pr = [p for p in range(max(lo, 2), hi) if all(p % d for d in range(2, int(p ** .5) + 1))]
        m = rng.random(n) < .5; a[m] = rng.choice(pr, m.sum())
    X = np.stack([enc(int(x), int(y), f) for x, y in zip(a, b)])
    Y = np.array([FAM[f][1](int(x), int(y)) for x, y in zip(a, b)])
    return X, Y


class Net:
    def __init__(s, rng):
        s.p = {"W1": rng.normal(0, (2 / IN) ** .5, (IN, H)).astype(np.float32), "b1": np.zeros(H, np.float32),
               "W2": rng.normal(0, (2 / H) ** .5, (H, H)).astype(np.float32), "b2": np.zeros(H, np.float32),
               "W3": rng.normal(0, (1 / H) ** .5, (H, C)).astype(np.float32), "b3": np.zeros(C, np.float32)}
        s.m = {k: np.zeros_like(v) for k, v in s.p.items()}; s.v = {k: np.zeros_like(v) for k, v in s.p.items()}; s.t = 0
        s.anchor = None; s.fisher = None

    def fwd(s, X):
        h1 = np.maximum(0, X @ s.p["W1"] + s.p["b1"]); h2 = np.maximum(0, h1 @ s.p["W2"] + s.p["b2"])
        z = h2 @ s.p["W3"] + s.p["b3"]; z -= z.max(1, keepdims=True); P = np.exp(z); P /= P.sum(1, keepdims=True)
        return h1, h2, P

    def grads(s, X, Y, w):
        h1, h2, P = s.fwd(X); n = len(Y); d = P.copy(); d[np.arange(n), Y] -= 1; d *= (w / n)[:, None]
        g = {"W3": h2.T @ d, "b3": d.sum(0)}; d2 = (d @ s.p["W3"].T) * (h2 > 0)
        g["W2"] = h1.T @ d2; g["b2"] = d2.sum(0); d1 = (d2 @ s.p["W2"].T) * (h1 > 0)
        g["W1"] = X.T @ d1; g["b1"] = d1.sum(0)
        return g, P

    def step(s, X, Y, w, lr, ewc=0.0):
        g, P = s.grads(X, Y, w); s.t += 1
        for k in s.p:
            if ewc and s.fisher is not None:
                g[k] = g[k] + ewc * s.fisher[k] * (s.p[k] - s.anchor[k])
            s.m[k] = .9 * s.m[k] + .1 * g[k]; s.v[k] = .999 * s.v[k] + .001 * g[k] ** 2
            s.p[k] -= lr * (s.m[k] / (1 - .9 ** s.t)) / (np.sqrt(s.v[k] / (1 - .999 ** s.t)) + 1e-8)
        return P

    def consolidate(s, X, Y):  # диагональ Фишера по памяти, якорь — нынешние веса
        f = {k: np.zeros_like(v) for k, v in s.p.items()}
        for i in range(0, len(Y), 64):
            g, _ = s.grads(X[i:i + 64], Y[i:i + 64], np.ones(len(Y[i:i + 64]), np.float32))
            for k in f: f[k] += g[k] ** 2
        tot = max(1, len(Y) // 64)
        new = {k: v / tot for k, v in f.items()}
        s.fisher = new if s.fisher is None else {k: .5 * s.fisher[k] + new[k] for k in new}
        s.anchor = {k: v.copy() for k, v in s.p.items()}


def evaluate(net, tests):
    out = []
    for f, (X, Y, Xo, Yo) in enumerate(tests):
        _, _, P = net.fwd(X); acc = float((P.argmax(1) == Y).mean()); conf = float(P.max(1).mean())
        _, _, Po = net.fwd(Xo); out.append({"acc": acc, "self": max(0.0, conf - acc), "conf": conf,
                                            "ood": float((Po.argmax(1) == Yo).mean())})
    return out


def run(days, state_dir, out_dir, budget_s):
    os.makedirs(state_dir, exist_ok=True); os.makedirs(out_dir, exist_ok=True)
    rng_t = np.random.default_rng(12345)  # отложенные тесты — свой поток, один на всю жизнь
    tests = [(*sample(rng_t, f, 500), *sample(rng_t, f, 500, TRAIN_MAX, OOD_MAX)) for f in range(F)]
    sp = os.path.join(state_dir, "state.npz"); meta_p = os.path.join(state_dir, "meta.json")
    nets = {}
    if os.path.exists(sp):
        z = np.load(sp, allow_pickle=False); meta = json.load(open(meta_p))
        for who in ("kid", "twin"):
            n = Net(np.random.default_rng(0)); n.p = {k: z[f"{who}.{k}"] for k in n.p}
            n.m = {k: z[f"{who}.m.{k}"] for k in n.p}; n.v = {k: z[f"{who}.v.{k}"] for k in n.p}; n.t = meta[who + "_t"]
            if f"{who}.F.W1" in z.files:
                n.fisher = {k: z[f"{who}.F.{k}"] for k in n.p}; n.anchor = {k: z[f"{who}.A.{k}"] for k in n.p}
            nets[who] = n
        mem = {"X": z["mem.X"].astype(np.float32), "Y": z["mem.Y"], "w": z["mem.w"]}
    else:
        base = Net(np.random.default_rng(1)); twin = Net(np.random.default_rng(1))
        nets = {"kid": base, "twin": twin}
        meta = {"day": 0, "stage": 0, "stage_days": 0, "best": {"kid": [0] * F, "twin": [0] * F}, "mood": 0.0, "seed": 7}
        mem = {"X": np.zeros((0, IN), np.float32), "Y": np.zeros(0, np.int64), "w": np.zeros(0, np.float32)}
    rng = np.random.default_rng(meta["seed"] + meta["day"])
    log_p = os.path.join(state_dir, "log.jsonl"); t0 = time.time()
    for _ in range(days):
        if time.time() - t0 > budget_s: print("стоп по времени"); break
        meta["day"] += 1; st = meta["stage"]; kid, twin = nets["kid"], nets["twin"]
        cur = evaluate(kid, tests)
        err = np.array([1 - cur[f]["acc"] + cur[f]["self"] for f in range(st + 1)]) + .02  # любопытство: незнание + самообман
        fam = np.where(rng.random(DAY) < .6, st, rng.choice(st + 1, DAY, p=err / err.sum()))
        fam_twin = np.where(rng.random(DAY) < .6, st, rng.integers(0, st + 1, DAY))
        dop = pain = 0.0; n_sk = 0
        for i in range(0, DAY, BATCH):
            frac = i / DAY; lr = 1e-3 * (1 - .5 * frac)  # усталость к вечеру
            fb = fam[i:i + BATCH]; X, Y = [], []
            for f in fb: x, y = sample(rng, int(f), 1); X.append(x[0]); Y.append(y[0])
            X = np.array(X); Y = np.array(Y)
            _, _, P = kid.fwd(X); conf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32)
            rpe = ok - conf; pn = (1 - ok) * conf
            dop = .9 * dop + .1 * float(rpe.mean()); pain = .9 * pain + .1 * float(pn.mean())
            meta["mood"] = .99 * meta["mood"] + .01 * float(rpe.mean())
            w = (1 + 2 * pn).astype(np.float32)  # боль усиливает урок
            kid.step(X, Y, w, lr * (1.2 if meta["mood"] > 0 else 1.0), ewc=50.0)
            pr = .05 + 2 * np.maximum(rpe, 0) + .5 * pn  # сны: удачи (дофамин) вдвое важнее, ошибки — реже (слова автора 12.12: «постоянные ошибки — ежедневный кошмар»)
            mem["X"] = np.concatenate([mem["X"], X]); mem["Y"] = np.concatenate([mem["Y"], Y]); mem["w"] = np.concatenate([mem["w"], pr.astype(np.float32)])
            Xt, Yt = [], []
            for f in fam_twin[i:i + BATCH]: x, y = sample(rng, int(f), 1); Xt.append(x[0]); Yt.append(y[0])
            twin.step(np.array(Xt), np.array(Yt), np.ones(len(Yt), np.float32), 1e-3)
        if len(mem["Y"]) > 20000:  # забывание памяти: остаются важные
            keep = np.argsort(-mem["w"] * rng.random(len(mem["w"])))[:20000]
            mem = {k: v[keep] for k, v in mem.items()}
        # ночь: малыш спит (повтор по приоритету боли + закрепление), близнец учит свежие примеры текущего урока
        p = mem["w"] / mem["w"].sum()
        for i in range(0, NIGHT, BATCH):
            idx = rng.choice(len(p), BATCH, p=p)
            kid.step(mem["X"][idx], mem["Y"][idx], np.ones(BATCH, np.float32), 5e-4, ewc=50.0)
            mem["w"][idx] *= .9
            X, Y = sample(rng, st, BATCH); twin.step(X, Y, np.ones(BATCH, np.float32), 1e-3)
        sub = rng.choice(len(mem["Y"]), min(2000, len(mem["Y"])), replace=False)
        kid.consolidate(mem["X"][sub], mem["Y"][sub])
        rec = {"day": meta["day"], "stage": st, "stage_name": FAM[st][0], "dopamine": round(dop, 4), "pain": round(pain, 4), "mood": round(meta["mood"], 4)}
        for who in ("kid", "twin"):
            ev = evaluate(nets[who], tests)
            for f in range(st + 1): meta["best"][who][f] = max(meta["best"][who][f], ev[f]["acc"])
            seen = range(st + 1)
            rec[who] = {"per": ev, "ignorance": float(np.mean([1 - ev[f]["acc"] for f in seen])),
                        "self_deception": float(np.mean([ev[f]["self"] for f in seen])),
                        "ood": float(np.mean([ev[f]["ood"] for f in seen])),
                        "forgetting": float(np.mean([meta["best"][who][f] - ev[f]["acc"] for f in seen]))}
        meta["stage_days"] += 1
        if st < F - 1 and (rec["kid"]["per"][st]["acc"] >= MASTER or meta["stage_days"] >= MAXDAYS_PER_STAGE):
            meta["stage"] += 1; meta["stage_days"] = 0; rec["unlocked"] = FAM[meta["stage"]][0]
        with open(log_p, "a") as fh: fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        k, t = rec["kid"], rec["twin"]
        print(f"день {rec['day']:3d} урок «{rec['stage_name']}»: малыш незн {k['ignorance']:.3f} самообм {k['self_deception']:.3f} "
              f"вне диап {k['ood']:.3f} забыв {k['forgetting']:.3f} | близнец незн {t['ignorance']:.3f} забыв {t['forgetting']:.3f}", flush=True)
    meta["kid_t"] = nets["kid"].t; meta["twin_t"] = nets["twin"].t
    arrs = {}
    for who, n in nets.items():
        for k in n.p:
            arrs[f"{who}.{k}"] = n.p[k]; arrs[f"{who}.m.{k}"] = n.m[k]; arrs[f"{who}.v.{k}"] = n.v[k]
            if n.fisher is not None: arrs[f"{who}.F.{k}"] = n.fisher[k]; arrs[f"{who}.A.{k}"] = n.anchor[k]
    arrs["mem.X"] = mem["X"].astype(np.uint8); arrs["mem.Y"] = mem["Y"]; arrs["mem.w"] = mem["w"]
    np.savez_compressed(sp, **arrs); json.dump(meta, open(meta_p, "w"), ensure_ascii=False, indent=1)
    import shutil; shutil.copy(log_p, os.path.join(out_dir, "log.jsonl"))


if __name__ == "__main__":
    days = int(sys.argv[1]); out = sys.argv[2]; state = sys.argv[3] if len(sys.argv) > 3 else "kid/state"
    budget = float(sys.argv[4]) if len(sys.argv) > 4 else 300 * 60
    run(days, state, out, budget)
