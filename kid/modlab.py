"""MODLAB (KIDLAB-01, волна 12, 14.12.2026): одна задача a mod m — порядок чтения против числа состояний автомата.
Гипотеза (ERRORS № 394, п. 7; волна 9, docs/2026-12-14_kid_waves_5_7.md): при чтении от младшей цифры естественный автомат
для a mod m имеет m·p состояний (p — период 10^t по модулю m), при чтении от старшей — m. Здесь нет учебного плана, эмоций и сна:
GRU (H 90) учит одну задачу на длинах 1–7. Модули 13 и 37 в волнах не участвовали — на них гипотеза проверяется вне данных,
которые её породили. Для одного сида lsb и msb получают одну инициализацию и одни и те же числа обучения (парный план).
python3 kid/modlab.py <out> [--steps N] [--seeds 0-9] [--mods 3,7,9,11,13,37] [--par 4]
python3 kid/modlab.py <out> --summary  — сводка по плану docs/2026-12-14_modlab.md: среднее и доля решённых сидов
(10 цифр ≥ 0,9; мера с двумя горбами) по модулю и порядку; парная разность msb − lsb, интервал — точка ± 1,96·ст. откл. бутстрепа по сидам."""
import argparse, glob, json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2

LENS = (1, 2, 3, 5, 7, 10, 13)  # обучение — длины 1–7; 10 и 13 — вне обучения
B = 32


def period(m):  # наименьшее p ≥ 1 с 10^p ≡ 1 (mod m); m взаимно просто с 10
    x, p = 10 % m, 1
    while x != 1:
        x, p = x * 10 % m, p + 1
    return p


def batch(rng, n, m, nd=None):
    """Числа как в kid2.batch: без nd — длина 1–7 и ведущие нули; с nd — ровно nd цифр. X[T, n, 10] от младшей цифры."""
    T = nd or int(rng.integers(1, 8))
    lo = 10 ** (T - 1) if nd else 0
    a = rng.integers(lo, 10 ** T, n)
    X = np.zeros((T, n, 10), np.float32)
    for t in range(T):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1
    return X, (a % m).astype(np.int64)


def flip(X, order):
    return np.ascontiguousarray(X[::-1]) if order == "msb" else X


def tests(m):  # общие для lsb и msb (те же числа), не зависят от сида
    r = np.random.default_rng(5000 + m)
    return {L: batch(r, 300, m, nd=L) for L in LENS}


def acc(net, X, Y):
    return float((net.fwd(X)[1].argmax(1) == Y).mean())


def run(job):
    m, order, seed, steps, out = job
    path = os.path.join(out, f"m{m}_{order}_s{seed}.json")
    if os.path.exists(path):
        return json.load(open(path))
    kid2.IN, kid2.C, kid2.H = 10, m, 90
    from gru import GRU
    t0 = time.time()
    net = GRU(np.random.default_rng([seed, m]))      # инициализация: одна для lsb и msb
    rng = np.random.default_rng([seed, m, 1])          # числа обучения: одни для lsb и msb
    T = {L: (flip(X, order), Y) for L, (X, Y) in tests(m).items()}
    curve = []
    for it in range(1, steps + 1):
        X, Y = batch(rng, B, m)
        net.step(flip(X, order), Y, np.ones(B, np.float32), 1e-3 if it <= .7 * steps else 3e-4)
        if it % (steps // 10) == 0:
            curve.append({"step": it, "acc5": acc(net, *T[5]), "acc10": acc(net, *T[10])})
    res = dict(m=m, order=order, seed=seed, steps=steps, period=period(m), states=m * period(m) if order == "lsb" else m,
               final={f"acc{L}": acc(net, *T[L]) for L in LENS},
               guess={f"guess{L}": float(np.bincount(T[L][1], minlength=m).max() / len(T[L][1])) for L in LENS},
               curve=curve, seconds=round(time.time() - t0, 1))
    json.dump(res, open(path, "w"))
    return res


def summary(out):
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "m*_s*.json")))]
    rng = np.random.default_rng(0); res = {}; lines = ["m  p | порядок состояний сидов: 1–3 / 5 / 7 / 10 / 13 цифр, доля решённых (10 ≥ 0,9), угадывание 10"]
    for m in sorted({r["m"] for r in R}):
        row = {}
        for o in ("lsb", "msb"):
            rs = sorted((r for r in R if r["m"] == m and r["order"] == o), key=lambda r: r["seed"])
            if not rs: continue
            f = lambda L: float(np.mean([r["final"][f"acc{L}"] for r in rs]))
            row[o] = {"n": len(rs), "seeds": [r["seed"] for r in rs], "states": rs[0]["states"], "guess10": rs[0]["guess"]["guess10"],
                      **{f"acc{L}": f(L) for L in LENS}, "acc1_3": float(np.mean([f(1), f(2), f(3)])),
                      "solved10": float(np.mean([r["final"]["acc10"] >= .9 for r in rs]))}
            x = row[o]
            lines.append(f"{m:3d} {rs[0]['period']} | {o} {x['states']:4d} {x['n']:2d}: {x['acc1_3']:.3f} / {x['acc5']:.3f} / {x['acc7']:.3f} / "
                         f"{x['acc10']:.3f} / {x['acc13']:.3f}, решено {x['solved10']:.1f}, угадывание {x['guess10']:.3f}")
        if "lsb" in row and "msb" in row:
            A = {r["seed"]: r["final"]["acc10"] for r in R if r["m"] == m and r["order"] == "lsb"}
            Bm = {r["seed"]: r["final"]["acc10"] for r in R if r["m"] == m and r["order"] == "msb"}
            d = np.array([Bm[s] - A[s] for s in sorted(set(A) & set(Bm))]); sd = float(np.std([rng.choice(d, len(d)).mean() for _ in range(4000)]))
            row["msb_minus_lsb10"] = [round(float(d.mean()), 4), round(float(d.mean()) - 1.96 * sd, 4), round(float(d.mean()) + 1.96 * sd, 4)]
            lines.append(f"      msb − lsb, 10 цифр (пары по сиду): {row['msb_minus_lsb10']}")
        res[str(m)] = row
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def main():
    if "--summary" in sys.argv:
        return summary([a for a in sys.argv[1:] if a != "--summary"][0])
    ap = argparse.ArgumentParser()
    ap.add_argument("out"); ap.add_argument("--steps", type=int, default=100000)
    ap.add_argument("--seeds", default="0-9"); ap.add_argument("--mods", default="3,7,9,11,13,37"); ap.add_argument("--par", type=int, default=1)
    a = ap.parse_args()
    s0, s1 = map(int, a.seeds.split("-")); mods = [int(x) for x in a.mods.split(",")]
    os.makedirs(a.out, exist_ok=True)
    jobs = [(m, o, s, a.steps, a.out) for s in range(s0, s1 + 1) for m in mods for o in ("lsb", "msb")]
    t0 = time.time()
    def report(r):
        print(f"m={r['m']:3d} {r['order']} сид {r['seed']}: 5 цифр {r['final']['acc5']:.3f} 10 цифр {r['final']['acc10']:.3f} "
              f"(угадывание {r['guess']['guess10']:.3f}) {r['seconds']:.0f} с, всего {time.time() - t0:.0f} с", flush=True)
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
