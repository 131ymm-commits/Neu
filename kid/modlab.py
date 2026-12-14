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
TMAX, MID, INMAX, KEY, FAR, CURVE = 7, 5, 7, 10, 13, (5, 7, 10)
# MODLAB-4 (--tmax 13): обучение на длинах 1–13; ключевая длина вне обучения 20, дальняя 26; счётчик — длины 14–28.
REGIMES = {7: dict(LENS=(1, 2, 3, 5, 7, 10, 13), MID=5, INMAX=7, KEY=10, FAR=13, CURVE=(5, 7, 10), CLENS=tuple(range(1, 17)), CEXT=tuple(range(8, 17))),
           13: dict(LENS=(1, 2, 3, 5, 7, 10, 13, 20, 26), MID=10, INMAX=13, KEY=20, FAR=26, CURVE=(5, 10, 13, 20), CLENS=tuple(range(1, 29)), CEXT=tuple(range(14, 29)))}
# MODLAB-6 (--ckpt): снимки счётчика раз в ckpt шагов; зонд — длины 14–16 (свой поток чисел), мера — 17–28; только режим 13
PROBE, MEAS = (14, 15, 16), tuple(range(17, 29))
# 5 и 7 цифр в режиме 13 добавлены после пилота MODLAB-4 (коммит 7dd7babc): у lsb на 10 цифрах было угадывание, и не было видно, докуда он учится внутри длин


def set_regime(tmax):
    global TMAX, LENS, MID, INMAX, KEY, FAR, CURVE, CLENS, CEXT
    g = REGIMES[tmax]; TMAX = tmax
    LENS, MID, INMAX, KEY, FAR, CURVE, CLENS, CEXT = g["LENS"], g["MID"], g["INMAX"], g["KEY"], g["FAR"], g["CURVE"], g["CLENS"], g["CEXT"]


def period(m):  # наименьшее p ≥ 1 с 10^p ≡ 1 (mod m); m взаимно просто с 10
    x, p = 10 % m, 1
    while x != 1:
        x, p = x * 10 % m, p + 1
    return p


def batch(rng, n, m, nd=None):
    """Числа как в kid2.batch: без nd — длина 1–TMAX (по умолчанию 1–7) и ведущие нули; с nd — ровно nd цифр. X[T, n, 10] от младшей цифры."""
    T = nd or int(rng.integers(1, TMAX + 1))
    if T > 18:  # MODLAB-4: 10^19 не помещается в int64 — по цифрам; остаток по Горнеру от старшей цифры
        D = rng.integers(0, 10, (T, n))
        if nd: D[T - 1] = rng.integers(1, 10, n)
        X = np.zeros((T, n, 10), np.float32); r = np.zeros(n, np.int64)
        for t in range(T): X[t, np.arange(n), D[t]] = 1
        for t in range(T - 1, -1, -1): r = (r * 10 + D[t]) % m
        return X, r
    lo = 10 ** (T - 1) if nd else 0
    a = rng.integers(lo, 10 ** T, n)
    X = np.zeros((T, n, 10), np.float32)
    for t in range(T):
        X[t, np.arange(n), (a // 10 ** t) % 10] = 1
    return X, (a % m).astype(np.int64)


def count_labels(X, m):  # MODLAB-3: число цифр по модулю m
    return np.full(X.shape[1], X.shape[0] % m, np.int64)


CLENS = tuple(range(1, 17)); CEXT = tuple(range(8, 17))  # MODLAB-3: длины проверки счётчика; вне обучения — 8–16 (при --tmax 13 — 1–28 и 14–28)


def tests_count(m):  # не зависят от сида; 200 чисел на длину
    r = np.random.default_rng(6000 + m)
    out = {}
    for L in CLENS:
        X, _ = batch(r, 200, m, nd=L); out[L] = (X, count_labels(X, m))
    return out


def probe_count(m):  # MODLAB-6: зонд снимков; свой поток (7000 + m), не 5000 + m и не 6000 + m; 200 чисел на длину
    r = np.random.default_rng(7000 + m)
    out = {}
    for L in PROBE:
        X, _ = batch(r, 200, m, nd=L); out[L] = (X, count_labels(X, m))
    return out


def nll(net, X, Y):
    P = net.fwd(X)[1]
    return float(-np.log(np.maximum(P[np.arange(len(Y)), Y], 1e-12)).mean())


def best_const(m):  # доля длин вне обучения (8–16 или 14–28), где верен лучший постоянный ответ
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
    tmax = job[7] if len(job) > 7 else 7; set_regime(tmax); tt = "" if tmax == 7 else f"_t{tmax}"
    wd = job[8] if len(job) > 8 else 0.; ck = job[9] if len(job) > 9 else 0  # MODLAB-6: развязанное затухание (как ветвь wd в lab.py), период снимков
    assert not ck or (task == "count" and tmax == 13); tt += f"_wd{wd:g}" if wd else ""
    assert clock == "none" or order == "lsb"; assert task == "mod" or clock == "none"
    path = os.path.join(out, f"m{m}_{order}{tt}_s{seed}.json" if clock == "none" else f"m{m}_{order}_{clock}{tt}_s{seed}.json")
    if task == "count": path = os.path.join(out, f"count{m}_{order}{tt}_s{seed}.json")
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
    if ck: Pr = probe_count(m)
    curve = []; snaps = []
    for it in range(1, steps + 1):
        X, Y = batch(rng, B, m)
        if task == "count": Y = count_labels(X, m)
        lr = 1e-3 if it <= .7 * steps else 3e-4
        net.step(add_clock(flip(X, order), clock, m, rc), Y, np.ones(B, np.float32), lr)
        if wd:
            for k in net.p: net.p[k] *= (1 - lr * wd)
        if ck and it % ck == 0:  # снимок: только чтение весов; потоки чисел и веса не трогает
            snaps.append({"step": it, "in": [acc(net, *T[L]) for L in range(1, TMAX + 1)],
                          "probe_acc": [acc(net, *Pr[L]) for L in PROBE], "probe_nll": [nll(net, *Pr[L]) for L in PROBE],
                          "meas": [acc(net, *T[L]) for L in MEAS]})
        if it % (steps // 10) == 0:
            curve.append({"step": it, **{f"acc{L}": acc(net, *T[L]) for L in CURVE}})
    per = period(m) if task == "mod" else None
    res = dict(m=m, order=order, clock=clock, task=task, seed=seed, steps=steps, period=per, **({} if tmax == 7 else {"tmax": tmax}),
               states=(m * per if order == "lsb" else m) if task == "mod" else m,
               final={f"acc{L}": acc(net, *T[L]) for L in (CLENS if task == "count" else LENS)},
               guess=({f"best_const_{CEXT[0]}_{CEXT[-1]}": best_const(m)} if task == "count" else
                      {f"guess{L}": float(np.bincount(T[L][1], minlength=m).max() / len(T[L][1])) for L in LENS}),
               curve=curve, **({"wd": wd} if wd else {}), **({"ckpt": ck, "snaps": snaps} if ck else {}), seconds=round(time.time() - t0, 1))
    json.dump(res, open(path, "w"))
    return res


def summary_clocks(out, R):
    """MODLAB-2: по модулю и виду входа позиции; главные разности — парные по сиду (phase и noise одной ширины: одна инициализация
    и одни числа; weight и none — одни числа, инициализация своя). Интервал — точка ± 1,96·ст. откл. бутстрепа по сидам."""
    rng = np.random.default_rng(0); res = {}; K = ("none", "phase", "weight", "noise")
    lines = [f"m  p | вход сидов: 1–3 / {MID} / {INMAX} / {KEY} / {FAR} цифр, доля решённых ({KEY} ≥ 0,9), угадывание {KEY}"]
    for m in sorted({r["m"] for r in R}):
        row = {}; by = {k: {r["seed"]: r for r in R if r["m"] == m and r["clock"] == k} for k in K}
        for k in K:
            rs = [by[k][s] for s in sorted(by[k])]
            if not rs: continue
            f = lambda L: float(np.mean([r["final"][f"acc{L}"] for r in rs]))
            inm = [r for r in rs if r["final"][f"acc{INMAX}"] >= .9]
            row[k] = {"n": len(rs), "seeds": sorted(by[k]), f"guess{KEY}": rs[0]["guess"][f"guess{KEY}"], **{f"acc{L}": f(L) for L in LENS},
                      "acc1_3": float(np.mean([f(1), f(2), f(3)])), f"solved{KEY}": float(np.mean([r["final"][f"acc{KEY}"] >= .9 for r in rs])),
                      f"n_acc{INMAX}_ge_09": len(inm), f"n_acc{KEY}_ge_09_of_those": sum(r["final"][f"acc{KEY}"] >= .9 for r in inm),
                      f"gap{INMAX}_{KEY}": f(INMAX) - f(KEY)}
            x = row[k]
            lines.append(f"{m:3d} {rs[0]['period']} | {k:6s} {x['n']:2d}: {x['acc1_3']:.3f} / {x[f'acc{MID}']:.3f} / {x[f'acc{INMAX}']:.3f} / "
                         f"{x[f'acc{KEY}']:.3f} / {x[f'acc{FAR}']:.3f}, решено {x[f'solved{KEY}']:.1f}, угадывание {x[f'guess{KEY}']:.3f}; "
                         f"{INMAX} цифр ≥ 0,9 у {x[f'n_acc{INMAX}_ge_09']}, из них {KEY} ≥ 0,9 у {x[f'n_acc{KEY}_ge_09_of_those']}")
        for a, b in (("phase", "noise"), ("weight", "noise"), ("phase", "none"), ("noise", "none"), ("weight", "phase")):  # weight − phase — с MODLAB-5, в конце: прежние поля бит в бит
            common = sorted(set(by[a]) & set(by[b]))
            if not common: continue
            for L in (MID, INMAX, KEY, FAR):
                d = np.array([by[a][s]["final"][f"acc{L}"] - by[b][s]["final"][f"acc{L}"] for s in common])
                sd = float(np.std([rng.choice(d, len(d)).mean() for _ in range(4000)]))
                row[f"{a}_minus_{b}{L}"] = [round(float(d.mean()), 4), round(float(d.mean()) - 1.96 * sd, 4), round(float(d.mean()) + 1.96 * sd, 4)]
            lines.append(f"      {a} − {b} (пары по сиду, n = {len(common)}): " + "; ".join(f"{L} цифр {row[f'{a}_minus_{b}{L}']}" for L in (MID, INMAX, KEY, FAR)))
        res[str(m)] = row
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def summary_count(out, R):
    """MODLAB-3: чистый счётчик. Внутри обучения — длины 1–TMAX; вне — CEXT (8–16 или 14–28). Решено: каждая длина вне обучения ≥ 0,9.
    Уровень — лучший постоянный ответ на длинах вне обучения."""
    e0, e1 = CEXT[0], CEXT[-1]
    res = {}; lines = [f"m | сидов: среднее на длинах 1–{TMAX} / {e0}–{e1}, доля решённых (каждая из {e0}–{e1} ≥ 0,9), лучшая константа на {e0}–{e1}"]
    for m in sorted({r["m"] for r in R}):
        rs = sorted((r for r in R if r["m"] == m), key=lambda r: r["seed"])
        ins = [float(np.mean([r["final"][f"acc{L}"] for L in range(1, TMAX + 1)])) for r in rs]
        ext = [float(np.mean([r["final"][f"acc{L}"] for L in CEXT])) for r in rs]
        sol = [min(r["final"][f"acc{L}"] for L in CEXT) >= .9 for r in rs]
        x = {"n": len(rs), "seeds": [r["seed"] for r in rs], f"best_const_{e0}_{e1}": best_const(m), f"in1_{TMAX}": float(np.mean(ins)),
             f"ext{e0}_{e1}": float(np.mean(ext)), "solved": float(np.mean(sol)), f"ext{e0}_{e1}_by_seed": ext,
             **{f"acc{L}": float(np.mean([r["final"][f"acc{L}"] for r in rs])) for L in CLENS}}
        res[str(m)] = x
        lines.append(f"{m:2d} | {x['n']:2d}: {x[f'in1_{TMAX}']:.3f} / {x[f'ext{e0}_{e1}']:.3f}, решено {x['solved']:.1f}, лучшая константа {x[f'best_const_{e0}_{e1}']:.3f}")
        lines.append(f"     по длинам {e0}–{e1}: " + " ".join(f"{x[f'acc{L}']:.2f}" for L in CEXT))
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


RULES = ("final", "probe_acc", "probe_first", "probe_nll", "rand", "oracle")


def select(r):
    """MODLAB-6: правила выбора снимка одного прогона. Кандидаты — снимки с точностью ≥ 0,99 на каждой длине 1–13 (только длины обучения).
    Правила видят только зонд 14–16 и длины обучения; мера 17–28 читается после выбора (первая линза). Без кандидатов все правила = final."""
    S = r["snaps"]; sol = [float(min(x["meas"]) >= .9) for x in S]; mm = [float(np.mean(x["meas"])) for x in S]
    pa = [float(np.mean(x["probe_acc"])) for x in S]; pn = [float(np.mean(x["probe_nll"])) for x in S]
    cand = [i for i, x in enumerate(S) if min(x["in"]) >= .99]
    assert S[-1]["step"] == r["steps"] and S[-1]["meas"] == [r["final"][f"acc{L}"] for L in MEAS]  # последний снимок — это итог
    pick = {"final": len(S) - 1}
    if cand:
        b = max(pa[i] for i in cand); pick["probe_acc"] = max(i for i in cand if pa[i] == b); pick["probe_first"] = min(i for i in cand if pa[i] == b)
        bn = min(pn[i] for i in cand); pick["probe_nll"] = max(i for i in cand if pn[i] == bn)
    else:
        pick.update(probe_acc=len(S) - 1, probe_first=len(S) - 1, probe_nll=len(S) - 1)
    out = {k: {"solved": sol[i], "mean": mm[i], "step": S[i]["step"], "promise": pa[i], "gap": pa[i] - mm[i]} for k, i in pick.items()}
    C = cand or [len(S) - 1]  # ожидание случайного кандидата и граница «оракул» — по тем же кандидатам
    out["rand"] = {"solved": float(np.mean([sol[i] for i in C])), "mean": float(np.mean([mm[i] for i in C])), "n_cand": len(cand)}
    out["oracle"] = {"solved": max(sol[i] for i in C), "mean": max(mm[i] for i in C)}
    return out


def summary_ckpt(out, C):
    """MODLAB-6: по плечу wd — доля решённых (каждая длина 17–28 ≥ 0,9) и среднее 17–28 по правилам выбора снимка;
    парные разности по сиду (правило − rand, правило − final; плечо wd − плечо 0 при одном правиле); интервал — точка ± 1,96·ст. откл. бутстрепа по сидам."""
    rng = np.random.default_rng(0); res = {}; lines = []
    def ci(d):
        d = np.asarray(d, float); sd = float(np.std([rng.choice(d, len(d)).mean() for _ in range(4000)]))
        return [round(float(d.mean()), 4), round(float(d.mean()) - 1.96 * sd, 4), round(float(d.mean()) + 1.96 * sd, 4)]
    arms = {}
    for r in C:
        arms.setdefault(str(r.get("wd", 0.)), {})[r["seed"]] = select(r)
    for w in sorted(arms, key=float):
        A = arms[w]; seeds = sorted(A); x = {"n": len(seeds), "seeds": seeds}
        lines.append(f"wd {w}, сидов {len(seeds)}: правило — доля решённых 17–28 / среднее 17–28 / медиана шага снимка / обещание зонда − мера")
        for k in RULES:
            x[k] = {"solved": float(np.mean([A[s][k]["solved"] for s in seeds])), "mean": float(np.mean([A[s][k]["mean"] for s in seeds])),
                    "by_seed_solved": [A[s][k]["solved"] for s in seeds]}
            if "step" in A[seeds[0]][k]:
                x[k]["median_step"] = float(np.median([A[s][k]["step"] for s in seeds])); x[k]["gap"] = float(np.mean([A[s][k]["gap"] for s in seeds]))
            lines.append(f"   {k:11s} {x[k]['solved']:.3f} / {x[k]['mean']:.3f}" + (f" / {x[k]['median_step']:.0f} / {x[k]['gap']:+.3f}" if "gap" in x[k] else ""))
        x["n_cand_median"] = float(np.median([A[s]["rand"]["n_cand"] for s in seeds]))
        for a in ("probe_nll", "probe_acc", "probe_first", "oracle"):
            for b in ("rand", "final"):
                for f in ("solved", "mean"):
                    x[f"{a}_minus_{b}_{f}"] = ci([A[s][a][f] - A[s][b][f] for s in seeds])
            lines.append(f"   {a} − rand: решено {x[f'{a}_minus_rand_solved']}, среднее {x[f'{a}_minus_rand_mean']}; "
                         f"{a} − final: решено {x[f'{a}_minus_final_solved']}, среднее {x[f'{a}_minus_final_mean']}")
        res[w] = x
    base = arms.get("0.0")
    for w in sorted(arms, key=float):
        if w == "0.0" or base is None: continue
        common = sorted(set(arms[w]) & set(base))
        for k in ("final", "probe_nll"):
            for f in ("solved", "mean"):
                res[w][f"{k}_wd_minus_0_{f}"] = ci([arms[w][s][k][f] - base[s][k][f] for s in common])
            lines.append(f"   wd {w} − wd 0 ({k}, пары по сиду, n = {len(common)}): решено {res[w][f'{k}_wd_minus_0_solved']}, среднее {res[w][f'{k}_wd_minus_0_mean']}")
    json.dump(res, open(os.path.join(out, "summary.json"), "w"), ensure_ascii=False, indent=1)
    open(os.path.join(out, "summary.txt"), "w").write("\n".join(lines) + "\n"); print("\n".join(lines))


def summary(out):
    C = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "count*_s*.json")))]
    R = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out, "m*_s*.json")))]
    tm = {r.get("tmax", 7) for r in C + R}; assert len(tm) == 1, f"в одной папке разные длины обучения: {tm}"; set_regime(tm.pop())
    if C and all("snaps" in r for r in C):
        return summary_ckpt(out, C)
    if C:
        assert not any("snaps" in r or "wd" in r for r in C), "в одной папке прогоны со снимками и без или с затуханием"
        return summary_count(out, C)
    if any(r.get("clock", "none") != "none" for r in R):
        return summary_clocks(out, R)
    rng = np.random.default_rng(0); res = {}
    lines = [f"m  p | порядок состояний сидов: 1–3 / {MID} / {INMAX} / {KEY} / {FAR} цифр, доля решённых ({KEY} ≥ 0,9), угадывание {KEY}"]
    for m in sorted({r["m"] for r in R}):
        row = {}
        for o in ("lsb", "msb"):
            rs = sorted((r for r in R if r["m"] == m and r["order"] == o), key=lambda r: r["seed"])
            if not rs: continue
            f = lambda L: float(np.mean([r["final"][f"acc{L}"] for r in rs]))
            row[o] = {"n": len(rs), "seeds": [r["seed"] for r in rs], "states": rs[0]["states"], f"guess{KEY}": rs[0]["guess"][f"guess{KEY}"],
                      **{f"acc{L}": f(L) for L in LENS}, "acc1_3": float(np.mean([f(1), f(2), f(3)])),
                      f"solved{KEY}": float(np.mean([r["final"][f"acc{KEY}"] >= .9 for r in rs]))}
            x = row[o]
            lines.append(f"{m:3d} {rs[0]['period']} | {o} {x['states']:4d} {x['n']:2d}: {x['acc1_3']:.3f} / {x[f'acc{MID}']:.3f} / {x[f'acc{INMAX}']:.3f} / "
                         f"{x[f'acc{KEY}']:.3f} / {x[f'acc{FAR}']:.3f}, решено {x[f'solved{KEY}']:.1f}, угадывание {x[f'guess{KEY}']:.3f}")
        if "lsb" in row and "msb" in row:
            A = {r["seed"]: r["final"][f"acc{KEY}"] for r in R if r["m"] == m and r["order"] == "lsb" and r.get("clock", "none") == "none"}
            Bm = {r["seed"]: r["final"][f"acc{KEY}"] for r in R if r["m"] == m and r["order"] == "msb"}
            d = np.array([Bm[s] - A[s] for s in sorted(set(A) & set(Bm))]); sd = float(np.std([rng.choice(d, len(d)).mean() for _ in range(4000)]))
            row[f"msb_minus_lsb{KEY}"] = [round(float(d.mean()), 4), round(float(d.mean()) - 1.96 * sd, 4), round(float(d.mean()) + 1.96 * sd, 4)]
            lines.append(f"      msb − lsb, {KEY} цифр (пары по сиду): {row[f'msb_minus_lsb{KEY}']}")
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
    ap.add_argument("--tmax", type=int, default=7, choices=sorted(REGIMES), help="MODLAB-4: длины обучения 1–tmax (7 или 13)")
    ap.add_argument("--wd", default="0", help="MODLAB-6: развязанное затухание весов через запятую (0 — без него), только --count")
    ap.add_argument("--ckpt", type=int, default=0, help="MODLAB-6: снимок раз в N шагов (зонд 14–16, мера 17–28), только --count --tmax 13")
    a = ap.parse_args()
    s0, s1 = map(int, a.seeds.split("-")); mods = [int(x) for x in a.mods.split(",")]
    os.makedirs(a.out, exist_ok=True)
    if a.count:
        jobs = [(m, "lsb", s, a.steps, a.out, "none", "count", a.tmax, float(w), a.ckpt) for s in range(s0, s1 + 1) for m in mods for w in a.wd.split(",")]
    elif a.clocks:
        jobs = [(m, "lsb", s, a.steps, a.out, c, "mod", a.tmax) for s in range(s0, s1 + 1) for m in mods for c in a.clocks.split(",")]
    else:
        jobs = [(m, o, s, a.steps, a.out, "none", "mod", a.tmax) for s in range(s0, s1 + 1) for m in mods for o in ("lsb", "msb")]
    t0 = time.time()
    def report(r):
        mid, key = REGIMES[r.get("tmax", 7)]["MID"], REGIMES[r.get("tmax", 7)]["KEY"]
        lvl = list(r["guess"].values())[-1] if r.get("task") == "count" else r["guess"][f"guess{REGIMES[r.get('tmax', 7)]['KEY']}"]
        print(f"m={r['m']:3d} {r['order']} {r.get('clock', 'none')} {r.get('task', 'mod')} t{r.get('tmax', 7)}" + (f" wd {r['wd']:g}" if "wd" in r else "") + f" сид {r['seed']}: "
              f"{mid} цифр {r['final'][f'acc{mid}']:.3f} {key} цифр {r['final'][f'acc{key}']:.3f} "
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
