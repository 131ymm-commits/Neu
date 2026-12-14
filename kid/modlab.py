"""MODLAB (KIDLAB-01, волна 12, 14.12.2026): одна задача a mod m — порядок чтения против числа состояний автомата.
Гипотеза (ERRORS № 394, п. 7; волна 9, docs/2026-12-14_kid_waves_5_7.md): при чтении от младшей цифры естественный автомат
для a mod m имеет m·p состояний (p — период 10^t по модулю m), при чтении от старшей — m. Здесь нет учебного плана, эмоций и сна:
GRU (H 90) учит одну задачу на длинах 1–7. Модули 13 и 37 в волнах не участвовали — на них гипотеза проверяется вне данных,
которые её породили. Для одного сида lsb и msb получают одну инициализацию и одни и те же числа обучения (парный план).
python3 kid/modlab.py <out> [--steps N] [--seeds 0-9] [--mods 3,7,9,11,13,37] [--par 4]
MODLAB-2 (--clock): к цифрам добавлен вход позиции, только для lsb. phase — номер позиции по модулю периода (one-hot p),
weight — множитель позиции 10^t mod m (one-hot m), noise — контроль: случайная метка из p значений на каждом шаге.
Гипотеза периода: если lsb проваливается из-за счётчика позиции, phase и weight его спасают, а noise — нет.
MODLAB-3 (--count): чистый счётчик — ответ = число цифр по модулю m (цифры не важны), обучение на длинах 1–7.
Переносится ли счётчик по модулю m за длины обучения? В наборе одной длины ответ один, и 13 mod m = 7 mod m = 1 при m = 2, 3, 6:
сеть, повторяющая за пределами обучения ответ длины 7, «решила» бы 13 цифр. Поэтому наборы счётчика — длины 1–16 подряд,
мера вне обучения — все длины 8–16 (решено: каждая ≥ 0,9), уровень — лучшая константа на длинах 8–16.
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


def count_labels(X, m):  # MODLAB-3: число цифр по модулю m
    return np.full(X.shape[1], X.shape[0] % m, np.int64)


CLENS = tuple(range(1, 17)); CEXT = tuple(range(8, 17))  # MODLAB-3: длины проверки счётчика; вне обучения — 8–16


def tests_count(m):  # не зависят от сида; 200 чисел на длину
    r = np.random.default_rng(6000 + m)
    out = {}
    for L in CLENS:
        X, _ = batch(r, 200, m, nd=L); out[L] = (X, count_labels(X, m))
    return out


def best_const(m):  # доля длин 8–16, где верен лучший постоянный ответ
    return max(sum(L % m == c for L in CEXT) for c in range(m)) / len(CEXT)


def flip(X, order):
    return np.ascontiguousarray(X[::-1]) if order == "msb" else X


def tests(m):  # общие для lsb и msb (те же числа), не зависят от сида
    r = np.random.default_rng(5000 + m)
    return {L: batch(r, 300, m, nd=L) for L in LENS}


def add_clock(X, kind, m, rng):
    """Вход позиции в порядке чтения от младшей цифры: шаг t — цифра при 10^t."""
    if kind == "none": return X
    T, n, _ = X.shape; p = period(m); k = m if kind == "weight" else p
    C = np.zeros((T, n, k), np.float32)
    for t in range(T):
        if kind == "phase": C[t, :, t % p] = 1
        elif kind == "weight": C[t, :, pow(10, t, m)] = 1
        else: C[t, np.arange(n), rng.integers(0, p, n)] = 1
    return np.concatenate([X, C], 2)


def acc(net, X, Y):
    return float((net.fwd(X)[1].argmax(1) == Y).mean())


def run(job):
    m, order, seed, steps, out = job[:5]; clock = job[5] if len(job) > 5 else "none"; task = job[6] if len(job) > 6 else "mod"
    assert clock == "none" or order == "lsb"; assert task == "mod" or clock == "none"
    path = os.path.join(out, f"m{m}_{order}_s{seed}.json" if clock == "none" else f"m{m}_{order}_{clock}_s{seed}.json")
    if task == "count": path = os.path.join(out, f"count{m}_{order}_s{seed}.json")
    if os.path.exists(path):
        return json.load(open(path))
    # period(m) только для задачи a mod m (m взаимно просто с 10); у счётчика m может делиться на 2 или 5 — там период не определён
    kid2.IN = 10 + (0 if clock == "none" else m if clock == "weight" else period(m)); kid2.C, kid2.H = m, 90
    from gru import GRU
    t0 = time.time()
    net = GRU(np.random.default_rng([seed, m]))      # инициализация: одна для lsb и msb
    rng = np.random.default_rng([seed, m, 1])          # числа обучения: одни для lsb и msb
    rc = np.random.default_rng([seed, m, 2])           # только для контроля noise; потоки инициализации и чисел не трогает
    T = {L: (add_clock(flip(X, order), clock, m, rc), Y) for L, (X, Y) in tests(m).items()}
    if task == "count": T = tests_count(m)
    curve = []
    for it in range(1, steps + 1):
        X, Y = batch(rng, B, m)
        if task == "count": Y = count_labels(X, m)
        net.step(add_clock(flip(X, order), clock, m, rc), Y, np.ones(B, np.float32), 1e-3 if it <= .7 * steps else 3e-4)
        if it % (steps // 10) == 0:
            curve.append({"step": it, "acc5": acc(net, *T[5]), "acc7": acc(net, *T[7]), "acc10": acc(net, *T[10])})
    per = period(m) if task == "mod" else None
    res = dict(m=m, order=order, clock=clock, task=task, seed=seed, steps=steps, period=per,
               states=(m * per if order == "lsb" else m) if task == "mod" else m,
               final={f"acc{L}": acc(net, *T[L]) for L in (CLENS if task == "count" else LENS)},
               guess=({"best_const_8_16": best_const(m)} if task == "count" else
                      {f"guess{L}": float(np.bincount(T[L][1], minlength=m).max() / len(T[L][1])) for L in LENS}),
               curve=curve, seconds=round(time.time() - t0, 1))
    json.dump(res, open(path, "w"))
    return res


def summary_clocks(out, R):
    """MODLAB-2: по модулю и виду входа позиции; главные разности — парные по сиду (phase и noise одной ширины: одна инициализация
    и одни числа; weight и none — одни числа, инициализация своя). Интервал — точка ± 1,96·ст. откл. бутстрепа по сидам."""
    rng = np.random.default_rng(0); res = {}; K = ("none", "phase", "weight", "noise")
    lines = ["m  p | вход сидов: 1–3 / 5 / 7 / 10 / 13 цифр, доля решённых (10 ≥ 0,9), угадывание 10"]
    for m in sorted({r["m"] for r in R}):
        row = {}; by = {k: {r["seed"]: r for r in R if r["m"] == m and r["clock"] == k} for k in K}
        for k in K:
            rs = [by[k][s] for s in sorted(by[k])]
            if not rs: continue
            f = lambda L: float(np.mean([r["final"][f"acc{L}"] for r in rs]))
            in7 = [r for r in rs if r["final"]["acc7"] >= .9]
            row[k] = {"n": len(rs), "seeds": sorted(by[k]), "guess10": rs[0]["guess"]["guess10"], **{f"acc{L}": f(L) for L in LENS},
                      "acc1_3": float(np.mean([f(1), f(2), f(3)])), "solved10": float(np.mean([r["final"]["acc10"] >= .9 for r in rs])),
                      "n_acc7_ge_09": len(in7), "n_acc10_ge_09_of_those": sum(r["final"]["acc10"] >= .9 for r in in7), "gap7_10": f(7) - f(10)}
            x = row[k]
            lines.append(f"{m:3d} {rs[0]['period']} | {k:6s} {x['n']:2d}: {x['acc1_3']:.3f} / {x['acc5']:.3f} / {x['acc7']:.3f} / "
                         f"{x['acc10']:.3f} / {x['acc13']:.3f}, решено {x['solved10']:.1f}, угадывание {x['guess10']:.3f}; "
                         f"7 цифр ≥ 0,9 у {x['n_acc7_ge_09']}, из них 10 ≥ 0,9 у {x['n_acc10_ge_09_of_those']}")
        for a, b in (("phase", "noise"), ("weight", "noise"), ("phase", "none"), ("noise", "none")):
            common = sorted(set(by[a]) & set(by[b]))
            if not common: continue
            for L in (5, 7, 10, 13):
                d = np.array([by[a][s]["final"][f"acc{L}"] - by[b][s]["final"][f"acc{L}"] for s in common])
                sd = float(np.std([rng.choice(d, len(d)).mean() for _ in range(4000)]))
                row[f"{a}_minus_{b}{L}"] = [round(float(d.mean()), 4), round(float(d.mean()) - 1.96 * sd, 4), round(float(d.mean()) + 1.96 * sd, 4)]
            lines.append(f"      {a} − {b} (пары по сиду, n = {len(common)}): " + "; ".join(f"{L} цифр {row[f'{a}_minus_{b}{L}']}" for L in (5, 7, 10, 13)))
        res[str(m)] = row
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def summary_count(out, R):
    """MODLAB-3: чистый счётчик. Внутри обучения — длины 1–7; вне — 8–16. Решено: каждая длина 8–16 ≥ 0,9.
    Уровень — лучший постоянный ответ на длинах 8–16."""
    res = {}; lines = ["m | сидов: среднее на длинах 1–7 / 8–16, доля решённых (каждая из 8–16 ≥ 0,9), лучшая константа на 8–16"]
    for m in sorted({r["m"] for r in R}):
        rs = sorted((r for r in R if r["m"] == m), key=lambda r: r["seed"])
        ins = [float(np.mean([r["final"][f"acc{L}"] for L in range(1, 8)])) for r in rs]
        ext = [float(np.mean([r["final"][f"acc{L}"] for L in CEXT])) for r in rs]
        sol = [min(r["final"][f"acc{L}"] for L in CEXT) >= .9 for r in rs]
        x = {"n": len(rs), "seeds": [r["seed"] for r in rs], "best_const_8_16": best_const(m), "in1_7": float(np.mean(ins)),
             "ext8_16": float(np.mean(ext)), "solved": float(np.mean(sol)), "ext8_16_by_seed": ext,
             **{f"acc{L}": float(np.mean([r["final"][f"acc{L}"] for r in rs])) for L in CLENS}}
        res[str(m)] = x
        lines.append(f"{m:2d} | {x['n']:2d}: {x['in1_7']:.3f} / {x['ext8_16']:.3f}, решено {x['solved']:.1f}, лучшая константа {x['best_const_8_16']:.3f}")
        lines.append("     по длинам 8–16: " + " ".join(f"{x[f'acc{L}']:.2f}" for L in CEXT))
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def summary(out):
    C = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "count*_s*.json")))]
    if C:
        return summary_count(out, C)
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "m*_s*.json")))]
    if any(r.get("clock", "none") != "none" for r in R):
        return summary_clocks(out, R)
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
    ap.add_argument("--clocks", default="", help="MODLAB-2: через запятую из phase, weight, noise, none — только lsb")
    ap.add_argument("--count", action="store_true", help="MODLAB-3: ответ = число цифр по модулю m (чистый счётчик), только lsb")
    a = ap.parse_args()
    s0, s1 = map(int, a.seeds.split("-")); mods = [int(x) for x in a.mods.split(",")]
    os.makedirs(a.out, exist_ok=True)
    if a.count:
        jobs = [(m, "lsb", s, a.steps, a.out, "none", "count") for s in range(s0, s1 + 1) for m in mods]
    elif a.clocks:
        jobs = [(m, "lsb", s, a.steps, a.out, c) for s in range(s0, s1 + 1) for m in mods for c in a.clocks.split(",")]
    else:
        jobs = [(m, o, s, a.steps, a.out) for s in range(s0, s1 + 1) for m in mods for o in ("lsb", "msb")]
    t0 = time.time()
    def report(r):
        lvl = r["guess"].get("guess10", r["guess"].get("best_const_8_16"))
        print(f"m={r['m']:3d} {r['order']} {r.get('clock', 'none')} {r.get('task', 'mod')} сид {r['seed']}: 5 цифр {r['final']['acc5']:.3f} 10 цифр {r['final']['acc10']:.3f} "
              f"(уровень {lvl:.3f}) {r['seconds']:.0f} с, всего {time.time() - t0:.0f} с", flush=True)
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
