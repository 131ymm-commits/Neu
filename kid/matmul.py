"""MATMUL (KIDLAB-01, 14.12.2026): умножение матриц для мозга размера малыша — одна задача на сеть (GRU H 90, Adam, как MODLAB).
Слова автора, 14.12.2026: «Хм а попробуй научить его матрицы перемножать. Сколько движений он делает для ответа?»
Задачи (правда — от кода, numpy; вход шага — пара цифр, как в мире 2: цифра a — входы 0–9, цифра b — 10–19):
  dot  — строка на столбец: Σ a_t·b_t mod 10. Длины обучения 1–7; вне обучения 10, 13, 20. Ход на шаг — одна пара.
  mat2 — две матрицы 2×2 из цифр. Шаг s = (i, k) по строкам несёт A[i][k] и B[i][k]; на каждом шаге — запрос (i, j), one-hot из 4.
         Ответ — (A·B)[i][j] mod 10. 4 шага на вопрос; полное произведение — 4 вопроса.
  mat3 — то же 3×3: 9 шагов, запрос из 9.
Проверка: dot — 300 векторов на длину; mat — 2000 новых пар матриц со случайным запросом (свой поток). Уровень — частый ответ набора.
Решено (мера с двумя горбами): dot — 10 цифр ≥ 0,9; mat — точность ≥ 0,9.
python3 kid/matmul.py <out> [--tasks dot,mat2,mat3] [--steps 100000] [--seeds 0-9] [--par 4]
python3 kid/matmul.py <out> --summary"""
import argparse, glob, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2

B, TMAX = 32, 7
DLENS = (1, 2, 3, 5, 7, 10, 13, 20)  # dot: 1–7 обучение, 10, 13, 20 — вне
NTEST = 2000


def dot_batch(rng, n, nd=None):
    T = nd or int(rng.integers(1, TMAX + 1))
    a = rng.integers(0, 10, (T, n)); b = rng.integers(0, 10, (T, n))
    X = np.zeros((T, n, 20), np.float32); idx = np.arange(n)
    for t in range(T):
        X[t, idx, a[t]] = 1; X[t, idx, 10 + b[t]] = 1
    return X, ((a * b).sum(0) % 10).astype(np.int64)


def mat_batch(rng, n, k):
    """k×k: A, B — цифры; шаг s = i·k + c несёт A[i][c] и B[i][c]; запрос q = i·k + j на каждом шаге; ответ (A·B)[i][j] mod 10."""
    A = rng.integers(0, 10, (n, k, k)); Bm = rng.integers(0, 10, (n, k, k)); q = rng.integers(0, k * k, n)
    C = np.einsum("nij,njl->nil", A, Bm) % 10
    T = k * k; X = np.zeros((T, n, 20 + T), np.float32); idx = np.arange(n)
    Af = A.reshape(n, T); Bf = Bm.reshape(n, T)
    for s in range(T):
        X[s, idx, Af[:, s]] = 1; X[s, idx, 10 + Bf[:, s]] = 1; X[s, idx, 20 + q] = 1
    return X, C.reshape(n, T)[idx, q].astype(np.int64), q


def acc(net, X, Y):
    return float((net.fwd(X)[1].argmax(1) == Y).mean())


def run(job):
    task, seed, steps, out = job
    path = os.path.join(out, f"{task}_s{seed}.json")
    if os.path.exists(path):
        return json.load(open(path))
    k = {"dot": 0, "mat2": 2, "mat3": 3}[task]
    kid2.IN = 20 + k * k; kid2.C, kid2.H = 10, 90
    from gru import GRU
    t0 = time.time()
    net = GRU(np.random.default_rng([seed, 7, k]))
    rng = np.random.default_rng([seed, 7, k, 1])
    rt = np.random.default_rng(8000 + k)  # проверочные наборы: свой поток, не зависят от сида
    if k:
        Xt, Yt, qt = mat_batch(rt, NTEST, k); T = {"all": (Xt, Yt)}
        guess = {"guess": float(np.bincount(Yt, minlength=10).max() / len(Yt))}
    else:
        T = {L: dot_batch(rt, 300, nd=L) for L in DLENS}
        guess = {f"guess{L}": float(np.bincount(T[L][1], minlength=10).max() / 300) for L in DLENS}
    curve = []
    for it in range(1, steps + 1):
        if k:
            X, Y, _ = mat_batch(rng, B, k)
        else:
            X, Y = dot_batch(rng, B)
        net.step(X, Y, np.ones(B, np.float32), 1e-3 if it <= .7 * steps else 3e-4)
        if it % (steps // 10) == 0:
            curve.append({"step": it, **({"acc": acc(net, *T["all"])} if k else {f"acc{L}": acc(net, *T[L]) for L in (5, 7, 10, 13)})})
    if k:
        P = net.fwd(Xt)[1].argmax(1)
        final = {"acc": float((P == Yt).mean()), "by_query": [float((P[qt == q] == Yt[qt == q]).mean()) for q in range(k * k)]}
    else:
        final = {f"acc{L}": acc(net, *T[L]) for L in DLENS}
    res = dict(task=task, seed=seed, steps=steps, k=k, moves_per_question=(k * k if k else "длина вектора"),
               params=int(sum(v.size for v in net.p.values())), final=final, guess=guess, curve=curve, seconds=round(time.time() - t0, 1))
    json.dump(res, open(path, "w"))
    return res


def summary(out):
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "*_s*.json")))]
    res = {}; lines = []
    for task in ("dot", "mat2", "mat3"):
        rs = sorted((r for r in R if r["task"] == task), key=lambda r: r["seed"])
        if not rs: continue
        if task == "dot":
            x = {"n": len(rs), **{f"acc{L}": float(np.mean([r["final"][f"acc{L}"] for r in rs])) for L in DLENS},
                 "solved10": float(np.mean([r["final"]["acc10"] >= .9 for r in rs])), "guess10": rs[0]["guess"]["guess10"],
                 "by_seed10": [round(r["final"]["acc10"], 4) for r in rs]}
            lines.append(f"dot, сидов {x['n']}: длины 1/3/7 — {x['acc1']:.3f}/{x['acc3']:.3f}/{x['acc7']:.3f}; вне 10/13/20 — "
                         f"{x['acc10']:.3f}/{x['acc13']:.3f}/{x['acc20']:.3f}; решено (10 ≥ 0,9) {x['solved10']:.1f}; угадывание на 10 {x['guess10']:.3f}")
        else:
            x = {"n": len(rs), "acc": float(np.mean([r["final"]["acc"] for r in rs])), "solved": float(np.mean([r["final"]["acc"] >= .9 for r in rs])),
                 "guess": rs[0]["guess"]["guess"], "by_seed": [round(r["final"]["acc"], 4) for r in rs]}
            lines.append(f"{task}, сидов {x['n']}: точность {x['acc']:.3f}, решено (≥ 0,9) {x['solved']:.1f}, угадывание {x['guess']:.3f}; по сидам {x['by_seed']}")
        res[task] = x
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def main():
    if "--summary" in sys.argv:
        return summary([a for a in sys.argv[1:] if a != "--summary"][0])
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--tasks", default="dot,mat2,mat3"); ap.add_argument("--steps", type=int, default=100000)
    ap.add_argument("--seeds", default="0-9"); ap.add_argument("--par", type=int, default=1)
    a = ap.parse_args(); s0, s1 = map(int, a.seeds.split("-")); os.makedirs(a.out, exist_ok=True)
    jobs = [(t, s, a.steps, a.out) for s in range(s0, s1 + 1) for t in a.tasks.split(",")]
    t0 = time.time()
    def report(r):
        f = r["final"]
        msg = (f"10 цифр {f['acc10']:.3f} 20 цифр {f['acc20']:.3f}" if r["task"] == "dot" else f"точность {f['acc']:.3f} (уровень {r['guess']['guess']:.3f})")
        print(f"{r['task']} сид {r['seed']}: {msg}; {r['seconds']:.0f} с, всего {time.time() - t0:.0f} с", flush=True)
    if a.par > 1:
        from multiprocessing import get_context
        with get_context("fork").Pool(a.par) as pool:
            for r in pool.imap_unordered(run, jobs):
                report(r)
    else:
        for j in jobs:
            report(run(j))


if __name__ == "__main__":
    main()
