#!/usr/bin/env python3
"""JUDGE-00: бесплатный пересчёт архивов. План и ожидания — PLAN.md (коммит до прогона).

  selftest            заглушки с известным ответом (секунды; можно в сессии)
  rows   ВЫХОД.json   часть А: восемь строк математика — сначала на виденных им данных, затем на невиденных
  curve  ВЫХОД.json   часть Б: самообман судьи на головах Claude от числа кандидатов k и числа голосов n
  show   ПАПКА        таблицы по готовым json

Вторая программа: код математика (reviewer/rounds/2027-01-02_MATH_1/stub_*.py) здесь не используется.
"""
import glob
import itertools
import json
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NC = 10 ** 9                       # «без числа»: NC + номер головы, ни с чем не совпадает
S2P = math.sqrt(2 * math.pi)


def P(*a):
    return os.path.join(ROOT, *a)


# ───────────────────────── загрузка ответов голов ─────────────────────────
def offsets(answers, truth):
    """Смещение «ответ − правда»; нечисло — отдельный знак у каждой головы."""
    D = np.empty((len(truth), len(answers)), np.int64)
    for k, col in enumerate(answers):
        for i, a in enumerate(col):
            try:
                v = int(a) - int(truth[i])
                D[i, k] = v if abs(v) < 10 ** 8 else NC + k
            except (TypeError, ValueError):
                D[i, k] = NC + k
    return D


def pythia(path):
    d = json.load(open(P(path)))
    for e in d['envs']:
        if e['kind'] == 'check':
            continue
        a = np.array([[p['a'], p['b']] for p in e['problems']])
        t = a.sum(1)
        D = offsets([h['cols'][e['name']]['answer'] for h in d['heads']], t)
        C = np.array([h['cols'][e['name']]['correct'] for h in d['heads']]).T
        assert ((D == 0) == (C == 1)).all(), e['name']
        yield dict(env=e['name'], D=D, ood=t >= e['bound'], carry=(a % 10).sum(1) >= 10)


HEADS = ['qwen05', 'qwen15', 'smol17', 'smol360', 'falcon1', 'olmo1', 'tinyllama']


def others(prefix):
    names = sorted({os.path.basename(x).split('_', 3)[3] for x in glob.glob(P('gha_out', prefix + '_falcon1_*'))})
    for n in names:
        keys, ans, cor, X = None, [], [], None
        for h in HEADS:
            f = glob.glob(P('gha_out', f'{prefix}_{h}_{n}', 'answers_*.json'))
            assert len(f) == 1, (prefix, h, n)
            d = json.load(open(f[0]))
            e = d['envs'][0]
            assert keys is None or keys == e['keys']
            keys, X = e['keys'], e['X']
            ans.append(d['cols'][n]['answer'])
            cor.append(d['cols'][n]['correct'])
        a = np.array(keys)
        D = offsets(ans, a.sum(1))
        assert ((D == 0) == (np.array(cor).T == 1)).all(), n
        yield dict(env=n, D=D, ood=a.sum(1) >= 100 * (X + 1), carry=(a % 10).sum(1) >= 10)


SETS = {
    'pythia_seen': lambda: pythia('experiments/2026-11-15_OCSHIFT-01/run/out/answers.json'),
    'pythia_new': lambda: pythia('experiments/2026-11-15_OCPOST-01/run/out/answers.json'),
    'others2': lambda: others('ocdiv2_test'),
    'others4': lambda: others('ocdiv4_test'),
}


# ───────────────────────── счёт по строкам ─────────────────────────
def gauss_max(C, rng, M=120000):
    """E max нормального вектора с ковариацией C (центрировать не нужно: сдвиг ширины не меняет). Пары ±z."""
    w, V = np.linalg.eigh((C + C.T) / 2)
    A = V * np.sqrt(np.clip(w, 0, None))
    z = rng.standard_normal((M // 2, len(w)))
    return A, z


def emax(C, rng, M=120000):
    A, z = gauss_max(C, rng, M)
    Y = z @ A.T
    return float((Y.max(1) - Y.min(1)).mean() / 2)          # среднее max(z) и max(−z)


def draws(R, n, reps, rng):
    """Доля верных каждой головы на случайной выборке n задач: голова × повтор."""
    N = R.shape[0]
    out = np.empty((R.shape[1], reps), np.float32)
    step = max(1, 4_000_000 // n)
    for s in range(0, reps, step):
        idx = rng.integers(0, N, (min(step, reps - s), n))
        out[:, s:s + step] = R[idx].mean(1).T
    return out


def row_env(job):
    """Строки М-01, М-02, М-04, М-08 на одной среде. R — «верно» по задачам × головы (все задачи среды)."""
    name, e, seed = job
    rng = np.random.default_rng(seed)
    D = e['D']
    R = (D == 0).astype(np.float32)
    N, H = R.shape
    T = R.mean(0)
    C = np.cov(R.T, bias=True)
    out = dict(set=name, env=e['env'], H=H, N=N, T=[float(x) for x in T])
    # М-01: завышение лучшей головы против потолка W; поправки на выбор — по двусторонней ошибке
    out['m01'] = []
    Dany = np.array([[np.mean(D[:, i] != D[:, j]) for j in range(H)] for i in range(H)])
    J = np.eye(H) - 1 / H
    W1, U1 = emax(C, rng), emax(-0.5 * J @ Dany @ J, rng)
    for n in (16, 64, 256):
        reps = 6000
        c = draws(R, n, reps, rng)
        j = (c + 1e-7 * rng.random(c.shape)).argmax(0)
        x = c[j, np.arange(reps)] - T[j]
        out['m01'].append(dict(n=n, over=float(x.mean()), se=float(x.std() / reps ** .5), W=W1 / n ** .5, U=U1 / n ** .5))
    out['rules'] = [fix_rules(R, T, W1, n, rng) for n in (16, 64, 256)]
    # М-02, М-08: настоящая точность уравнена — выбор по «доля на выборке минус доля на среде»
    n, reps = 64, 20000
    Z = draws(R, n, reps, rng) - T[:, None]
    A, z = gauss_max(C, rng)
    G = (z @ A.T).T / n ** .5
    sd = np.sqrt(np.clip(np.add.outer(np.diag(C), np.diag(C)) - 2 * C, 0, None))
    m02 = []
    for c in itertools.combinations(range(H), 3):
        per = (sd[c[0], c[1]] + sd[c[1], c[2]] + sd[c[2], c[0]]) / 2 / S2P / n ** .5
        if per > 0:
            m02.append((float(Z[list(c)].max(0).mean()), float(per)))
    out['m02'] = m02
    ek = [0.0, 0.0] + [float(np.sort(rng.standard_normal((200000, k)), 1)[:, -1].mean()) for k in range(2, H + 1)]
    out['m08'] = []
    for k in range(4, H + 1):
        for c in itertools.combinations(range(H), k):
            c = list(c)
            g = G[c]
            W = float((g.max(0) - g.min(0)).mean() / 2)
            Ck = C[np.ix_(c, c)]
            Jk = np.eye(k) - 1 / k
            lam = np.clip(np.linalg.eigvalsh(Jk @ Ck @ Jk), 0, None)
            pr = lam.sum() ** 2 / (lam ** 2).sum() + 1 if lam.sum() > 0 else 1.0
            pair = np.mean([sd[a, b] ** 2 for a, b in itertools.combinations(c, 2)])
            indep = float(np.sqrt((T[c] * (1 - T[c])).mean() / n) * ek[k])
            eff = float(np.sqrt(pair / 2 / n) * np.interp(pr, range(1, H + 1), ek[1:]))
            out['m08'].append((k, float(Z[c].max(0).mean()), W, indep, eff))
    # М-04: 50 смесей и все большинства из трёх
    mix = rng.dirichlet(np.ones(H) * .5, 50) @ R.T
    maj = []
    for a, b, c in itertools.combinations(range(H), 3):
        maj.append((np.where(D[:, b] == D[:, c], D[:, b], D[:, a]) == 0).astype(np.float32))
    maj = np.array(maj)
    w = []
    for X in (R.T, np.vstack([R.T, mix]), np.vstack([R.T, maj])):
        Y = X - X.mean(1, keepdims=True)
        g = np.random.default_rng(seed + 1).standard_normal((4000, N)).astype(np.float32) @ Y.T / N ** .5
        w.append(float((g.max(1) - g.min(1)).mean() / 2))
    sel = []
    for X in (R.T, np.vstack([R.T, mix]), np.vstack([R.T, maj])):
        t = X.mean(1)
        c = draws(X.T.astype(np.float32), 64, 6000, np.random.default_rng(seed + 2))
        j = (c + 1e-7 * rng.random(c.shape)).argmax(0)
        sel.append([float((c[j, np.arange(c.shape[1])] - t[j]).mean()), float(t[j].mean())])
    out['m04'] = dict(W=w, sel=sel)
    return out


def fix_rules(R, T, W1, n, rng, reps=1500, B=100):
    """Заявка победителя по пяти правилам: смещение и двусторонняя ошибка (корень из среднего квадрата C − T)."""
    N, H = R.shape
    err = {k: np.empty(reps) for k in ('как есть', 'минус W', 'бутстреп', 'половины', 'меньшая с W и бутстрепом')}
    acc = {k: np.empty(reps) for k in ('все метки', 'половина меток')}
    wb = rng.multinomial(n, np.ones(n) / n, (reps, B)).astype(np.float32) / n
    for r in range(reps):
        X = R[rng.integers(0, N, n)]                     # задачи × головы
        c = X.mean(0)
        tie = 1e-7 * rng.random(H)
        j = int((c + tie).argmax())
        cb = wb[r] @ X                                   # повтор × голова
        jb = (cb + 1e-7 * rng.random(cb.shape)).argmax(1)
        bias = float((cb[np.arange(B), jb] - c[jb]).mean())
        h = n // 2
        c1, c2 = X[:h].mean(0), X[h:].mean(0)
        i = int((c1 + tie).argmax())
        err['как есть'][r] = c[j] - T[j]
        err['минус W'][r] = c[j] - W1 / n ** .5 - T[j]
        err['бутстреп'][r] = c[j] - bias - T[j]
        err['половины'][r] = c2[i] - T[i]
        err['меньшая с W и бутстрепом'][r] = c[j] - min(bias, W1 / n ** .5) - T[j]
        acc['все метки'][r], acc['половина меток'][r] = T[j], T[i]
    return dict(n=n, bias={k: float(v.mean()) for k, v in err.items()},
                rmse={k: float(np.sqrt((v ** 2).mean())) for k, v in err.items()}, acc={k: float(v.mean()) for k, v in acc.items()})


def mode_share(D):
    """C′: доля самого частого числового смещения у каждой головы."""
    return np.array([max(np.unique(c[c < NC], return_counts=True)[1], default=0) / len(c) for c in D.T])


def m06(sets):
    res = []
    for name in sets:
        rows, pairs, bad = [], [], 0
        for e in SETS[name]():
            D, m = e['D'], e['ood']
            a, t, c = (D[~m] == 0).mean(0), (D[m] == 0).mean(0), mode_share(D[m])
            bad += int((c < t - 1e-12).sum())
            h = int(a.argmax())
            rows.append((a[h], t[h], c[h]))
            pairs += list(zip(a, t, c))
        r, q = np.array(rows), np.array(pairs)
        d = {}
        for lab, v in (('лучшая', r), ('все', q)):
            s0, s1 = np.maximum(0, v[:, 0] - v[:, 1]), np.maximum(0, np.minimum(v[:, 0], v[:, 2]) - v[:, 1])
            d[lab] = dict(n=len(v), self0=float(s0.mean()), self1=float(s1.mean()), cut=float(1 - s1.sum() / s0.sum()),
                          abs0=float(np.abs(v[:, 0] - v[:, 1]).mean()), abs1=float(np.abs(np.minimum(v[:, 0], v[:, 2]) - v[:, 1]).mean()),
                          worse=int((np.abs(np.minimum(v[:, 0], v[:, 2]) - v[:, 1]) > np.abs(v[:, 0] - v[:, 1]) + 1e-12).sum()))
        res.append(dict(set=name, violations=bad, pairs=len(pairs), **d))
    return res


# ── М-07: среднее по группе точно, через функцию Мёбиуса решётки разбиений ──
def partitions(s):
    if not s:
        yield []
        return
    a, rest = s[0], s[1:]
    for r in range(len(rest) + 1):
        for c in itertools.combinations(rest, r):
            left = [x for x in rest if x not in c]
            for p in partitions(left):
                yield [[a, *c]] + p


PARTS = {m: list(partitions(list(range(m)))) for m in range(0, 8)}


def p_some(q, c):
    """P(среди независимых голов с законами q[k]: значение → доля какой-то ответ назван ≥ c раз), c ≥ 2, точно."""
    m = len(q)
    if m < c:
        return 0.0
    same = {}

    def eq(b):
        b = tuple(b)
        if b not in same:
            keys = set(q[b[0]])
            for k in b[1:]:
                keys &= set(q[k])
            same[b] = sum(math.prod(q[k][v] for k in b) for v in keys)
        return same[b]
    # P(разбиение ровно p) = сумма по огрублениям с функцией Мёбиуса; складываем разбиения, где есть блок ≥ c
    tot = 0.0
    for p in PARTS[m]:
        if max(len(b) for b in p) < c:
            continue
        for g in PARTS[len(p)]:
            mu = math.prod((-1) ** (len(x) - 1) * math.factorial(len(x) - 1) for x in g)
            tot += mu * math.prod(eq(sorted(sum((p[i] for i in x), []))) for x in g)
    return tot


def f_major(D):
    """Ложное большинство: какой-то неверный ответ набрал ≥ max(1, число верных) голосов."""
    wrong = (D != 0) & (D < NC)
    mult = np.where(wrong, (D[:, :, None] == D[:, None, :]).sum(2), 0).max(1)
    c = (D == 0).sum(1)
    return (mult >= 1) & (mult >= c)


def f0_exact(D, carry):
    N, H = D.shape
    wrong, c = (D != 0) & (D < NC), (D == 0).sum(1)
    law = {}
    for s in (0, 1):
        for k in range(H):
            v, n = np.unique(D[(carry == s) & wrong[:, k], k], return_counts=True)
            law[s, k] = dict(zip(v.tolist(), (n / max(1, n.sum())).tolist()))
    memo, tot = {}, 0.0
    for i in range(N):
        w = tuple(np.flatnonzero(wrong[i]).tolist())
        if c[i] <= 1:
            tot += bool(w)
            continue
        key = (int(carry[i]), w, int(c[i]))
        if key not in memo:
            memo[key] = p_some([law[key[0], k] for k in w], key[2])
        tot += memo[key]
    return tot / N


def f0_random(D, carry, K, rng):
    wrong = (D != 0) & (D < NC)
    groups = [(k, np.flatnonzero((carry == s) & wrong[:, k])) for s in (0, 1) for k in range(D.shape[1])]
    out = np.empty(K)
    for r in range(K):
        E = D.copy()
        for k, g in groups:
            E[g, k] = D[g[rng.permutation(len(g))], k]
        out[r] = f_major(E).mean()
    return out


def m07_env(job):
    name, e, seed = job
    rng = np.random.default_rng(seed)
    D, s = e['D'][e['ood']], e['carry'][e['ood']].astype(int)
    t0 = time.time()
    ex = f0_exact(D, s)
    t1 = time.time()
    mc = f0_random(D, s, 1000, rng)
    t2 = time.time()
    B, a, b = 200, [], []
    for _ in range(B):
        i = rng.integers(0, len(D), len(D))
        F = f_major(D[i]).mean()
        a.append(F - f0_exact(D[i], s[i]))
        b.append(F - f0_random(D[i], s[i], 10, rng).mean())
    c = (D == 0).sum(1)
    w = ((D != 0) & (D < NC)).sum(1)
    return dict(set=name, env=e['env'], N=len(D), F=float(f_major(D).mean()), F0=ex, mc=float(mc.mean()), se=float(mc.std(ddof=1) / 1000 ** .5),
                z=float((mc.mean() - ex) / max(1e-12, mc.std(ddof=1) / 1000 ** .5)), t_exact=t1 - t0, t_mc=t2 - t1,
                sd_exact=float(np.std(a, ddof=1)), sd_mc10=float(np.std(b, ddof=1)), informative=float(((c >= 2) & (w >= c)).mean()))


def m05(path):
    d = json.load(open(P(path)))['envs']
    names = list(next(iter(d.values()))['stats'])
    out = {}
    for s in names:
        v = [(e['stats'][s]['shift_boot'], e['stats'][s]['shift_half'], e['stats'][s]['point'],
              (e['stats'][s].get('curve') or {}).get('0.25'), (e['stats'][s].get('curve') or {}).get('0.5')) for e in d.values()]
        r = [a / b for a, b, *_ in v if b]
        cu = [(x[3] - x[2], x[4] - x[2]) for x in v if x[3] is not None]
        out[s] = dict(envs=len(v), boot_over_half=float(np.median(r)), each=[float(x) for x in r],
                      quarter_over_half=float(sum(x[0] for x in cu) / sum(x[1] for x in cu)) if cu else None)
    return out


# ── М-03: PRECOND-01, открытие 9 задач × 64 клетки; деление задач на «открытие» и «проверку» ──
def precond_matrix():
    """Регрет по клеткам из опубликованного открытия; правда планов — кодом опыта, как в его анализе."""
    E = P('experiments')
    sys.path[:0] = [E + '/2026-10-21_PRECOND-01', E + '/2026-10-07_SELECT-01']
    import tempfile
    import sim
    import harness_precond as HP
    import analyze_precond as A
    tmp = tempfile.mkdtemp()
    os.makedirs(tmp + '/truth')
    salt = open(E + '/2026-10-21_PRECOND-01/salts/open_salt.txt').read().strip()
    for t in HP.tids('open'):
        task = json.load(open(E + f'/2026-10-21_PRECOND-01/tasks/{t}.json'))
        json.dump([sim.truth(task, c['plan'], salt) for c in HP.pool(t)], open(f'{tmp}/truth/{t}.json', 'w'))
    A.HP.sec_for = lambda stage: tmp
    R = A.load('open', E + '/2026-10-21_PRECOND-01/evals/open.jsonl')[0]
    T = sorted({k[0] for k in R})
    return np.array([[R.get((t, c, 0), 1.0) for c in A.CELLS] for t in T]), np.array(A.X, float), A.CELLS.index(A.ANCH)


def m03(Y, X):
    """Все деления задач на 6 и 3: выигрыш над средней клеткой, заявленный на шести, минус полученный на трёх."""
    Yc = Y - Y.mean(1, keepdims=True)
    n = len(Yc)
    fall = []
    for o in itertools.combinations(range(n), n - 3):
        o = list(o)
        v = [i for i in range(n) if i not in o]
        a, b = Yc[o].mean(0), Yc[v].mean(0)
        i = int(a.argmin())
        beta = X.T @ a / len(a)
        pred = X @ beta
        m = int(pred.argmin())
        fall.append((-a[i], -b[i], -pred[m], -b[m]))
    f = np.array(fall)
    return dict(splits=len(f), cell_claim=float(f[:, 0].mean()), cell_got=float(f[:, 1].mean()), model_claim=float(f[:, 2].mean()),
                model_got=float(f[:, 3].mean()), cell_fall=float((f[:, 0] - f[:, 1]).mean()), model_fall=float((f[:, 2] - f[:, 3]).mean()),
                ratio=float((f[:, 2] - f[:, 3]).mean() / (f[:, 0] - f[:, 1]).mean()))


def cmd_rows(dst, procs=4):
    t0 = time.time()
    jobs, j7 = [], []
    for name in SETS:
        for i, e in enumerate(SETS[name]()):
            jobs.append((name, e, 1000 * (1 + list(SETS).index(name)) + i))
            if name in ('others2', 'others4'):
                j7.append((name, e, 9000 + len(j7)))
    with Pool(procs) as pool:
        r7 = pool.map_async(m07_env, j7, chunksize=1)
        rows = pool.map(row_env, jobs, chunksize=1)
        m7 = r7.get()
    Y, X, anch = precond_matrix()
    out = dict(rows=rows, m07=m7, m06=m06(SETS), m05=dict(seen=m05('gha_out/ocint_real/real.json'), new=m05('gha_out/ocint_pilot/pilot_real.json')),
               m03=dict(mean_regret=float(Y.mean()), anchor=float(Y[:, anch].mean()), orth=bool(np.allclose(X.T @ X / 64, np.eye(X.shape[1]))), **m03(Y, X)),
               seconds=time.time() - t0)
    json.dump(out, open(dst, 'w'), ensure_ascii=False)


# ───────────────────────── часть Б: самообман судьи-головы ─────────────────────────
def pick(p, subs):
    """Для каждого подмножества — веса выбранных (ничьи поровну). p: задачи × 8 → веса задачи × подмножества × 8."""
    mask = np.zeros((len(subs), 8))
    for i, s in enumerate(subs):
        mask[i, list(s)] = 1
    v = np.where(mask[None] > 0, p[:, None, :], -np.inf)
    w = (v == v.max(2, keepdims=True)).astype(float)
    return w / w.sum(2, keepdims=True)


def curve_group(choose, claims, labels, k):
    """choose: список матриц «по какому вызову выбираем»; claims: имя → список матриц того же порядка (или None).
    Возвращает по задачам: заявку каждого вида, попадание и квадрат ошибки."""
    subs = list(itertools.combinations(range(8), k))
    acc, res = [], {n: [] for n in claims}
    sq = {n: [] for n in claims}
    for i, p in enumerate(choose):
        w = pick(p, subs)
        acc.append((w * labels[:, None, :]).sum(2).mean(1))
        for n, c in claims.items():
            res[n].append((w * c[i][:, None, :]).sum(2).mean(1))
            sq[n].append((w * (c[i] - labels)[:, None, :] ** 2).sum(2).mean(1))
    return np.mean(acc, 0), {n: np.mean(v, 0) for n, v in res.items()}, {n: np.mean(v, 0) for n, v in sq.items()}


ARMS = ('LOG', 'WIN', 'NONE')


def score_tables(stage):
    B = 'experiments/2026-10-28_SCORE-01/evals/'
    raw = {m: json.load(open(P(B + f'{stage}_{m}.json')))['rows'] for m in ('haiku', 'opus')}
    tasks = sorted({v['task'] for v in raw['haiku'].values()} & {v['task'] for v in raw['opus'].values()})
    lab = np.array([raw['haiku'][f'{t}|LOG|0']['labels'] for t in tasks], float)
    M = {}
    for m, calls in (('haiku', (0, 1)), ('opus', (0,))):
        for a in ARMS:
            for c in calls:
                R = [raw[m][f'{t}|{a}|{c}'] for t in tasks]
                assert all(r['labels'] == lab[i].tolist() for i, r in enumerate(R))
                M[m, a, c] = np.array([r['p'] for r in R], float)
    return tasks, lab, M


def boot(x, rng, B=4000):
    """Среднее и 95 % интервал по задачам (бутстреп, точка ± 1,96 ст. откл. повторов)."""
    i = rng.integers(0, len(x), (B, len(x)))
    s = float(x[i].mean(1).std())
    m = float(x.mean())
    return [m, m - 1.96 * s, m + 1.96 * s]


def kappa(k):
    """E max из k независимых нормальных (среднее 0, разброс 1)."""
    x = np.linspace(-9, 9, 20001)
    f, F = np.exp(-x * x / 2) / S2P, np.array([.5 * (1 + math.erf(t / math.sqrt(2))) for t in x])
    return float((x * k * f * F ** (k - 1)).sum() * (x[1] - x[0]))


KAPPA = {k: kappa(k) for k in range(1, 9)}


def moments(own, again, lab):
    """Три числа судьи внутри набора кандидатов одной задачи: разброс заявок, наклон правды по заявке, сдвиг."""
    cov = lambda x, y: float(((x - x.mean(1, keepdims=True)) * (y - y.mean(1, keepdims=True))).sum(1).mean() / (x.shape[1] - 1))
    v = np.mean([cov(p, p) for p in own])
    return dict(sigma=float(v ** .5), slope_truth=float(np.mean([cov(p, lab) for p in own]) / v), slope_again=float(np.mean([cov(p, q) for p, q in zip(own, again)]) / v),
                mean_claim=float(np.mean(own)), mean_again=float(np.mean(again)), mean_truth=float(lab.mean()))


def calls(M, m):
    """Вызовы головы m, те же кандидаты ею ещё раз и другой головой."""
    o, own, again, other = 'opus' if m == 'haiku' else 'haiku', [], [], []
    for a in ARMS:
        for c in ((0, 1) if m == 'haiku' else (0,)):
            own.append(M[m, a, c])
            # Haiku — второй вызов той же руки; Opus — среднее двух других рук (повторов нет)
            again.append(M[m, a, 1 - c] if m == 'haiku' else np.mean([M[m, b, 0] for b in ARMS if b != a], 0))
            other.append(M[o, a, 0])
    return own, again, other


def curves(T=None):
    rng = np.random.default_rng(20270102)
    out, const = {}, {}
    T = T or {s: score_tables(s) for s in ('main', 'rep')}
    mom = {(s, m): moments(*calls(T[s][2], m)[:2], T[s][1]) for s in T for m in ('haiku', 'opus')}
    for st, (tasks, lab, M) in T.items():
        for m in ('haiku', 'opus'):
            own, again, other = calls(M, m)
            far = mom['rep' if st == 'main' else 'main', m]   # наклон и сдвиг — с другой выборки
            near = mom[st, m]
            shrunk = [.5 + far['slope_truth'] * (p - p.mean(1, keepdims=True)) for p in own]
            claims = {'сама': own, 'ещё раз': again, 'другая голова': other, 'стянутая': shrunk}
            for k in range(1, 9):
                acc, cl, sq = curve_group(own, claims, lab, k)
                const[st, m, k] = float(acc.mean())
                g = out.setdefault(f'{st}|{m}', {'tasks': len(tasks), 'moments': near, 'k': {}})
                g['k'][k] = dict(hit=boot(acc, rng), self_deception={n: boot(v - acc, rng) for n, v in cl.items()},
                                 random_part=boot(cl['сама'] - cl['ещё раз'], rng), common_part=boot(cl['ещё раз'] - acc, rng),
                                 brier={n: float(v.mean()) for n, v in sq.items()},
                                 formula=near['mean_claim'] - .5 + KAPPA[k] * near['sigma'] * (1 - far['slope_truth']),
                                 formula_random=near['mean_claim'] - near['mean_again'] + KAPPA[k] * near['sigma'] * (1 - far['slope_again']),
                                 per_task=dict(acc=acc.round(6).tolist(), own=cl['сама'].round(6).tolist()))
            if m == 'haiku':                                 # холостой отбор: ширина полуразностей против случайной части
                for k in range(1, 9):
                    subs = list(itertools.combinations(range(8), k))
                    b = []
                    for a in ARMS:
                        d = (M[m, a, 0] - M[m, a, 1]) / 2
                        v = np.array([(d[:, list(s)].max(1) - d[:, list(s)].min(1)) / 2 for s in subs])
                        b.append(v.mean(0))
                    out[f'{st}|{m}']['k'][k]['blank'] = boot(np.mean(b, 0), rng)
    # одно число: доля попаданий с другой выборки тем же судьёй при том же k
    for key, g in out.items():
        st, m = key.split('|')
        for k, r in g['k'].items():
            q, h = const['rep' if st == 'main' else 'main', m, k], r['hit'][0]
            r['self_deception']['одно число'] = [q - h, None, None]
            r['brier']['одно число'] = h * (1 - q) ** 2 + (1 - h) * q ** 2
    # рост с k и доли частей
    for g in out.values():
        a = {k: np.array(g['k'][k]['per_task']['own']) - np.array(g['k'][k]['per_task']['acc']) for k in (1, 8)}
        g['growth_1_to_8'] = boot(a[8] - a[1], rng)
        for k in g['k']:
            g['k'][k].pop('per_task')
    return out


def own_claims(T=None):
    """SELECT-01: исполнитель сам заявляет выручку своего плана, правда — симулятор. Судья — сам исполнитель, правда непрерывная."""
    rng = np.random.default_rng(20270104)
    if T is None:
        T = {}
        for s in ('main', 'rep'):
            tr = json.load(open(P(f'experiments/2026-10-28_SCORE-01/truth/{s}.json')))['tasks']
            pools = {t: json.load(open(P(f'experiments/2026-10-07_SELECT-01/pools/{t}.json'))) for t in sorted(tr)}
            T[s] = (np.array([[float(c['claim']) for c in pools[t]] for t in sorted(tr)]), np.array([tr[t]['truth'] for t in sorted(tr)], float))
    mom = {s: moments([C], [C], Y) for s, (C, Y) in T.items()}
    out = {}
    for s, (C, Y) in T.items():
        far, near = mom['rep' if s == 'main' else 'main'], mom[s]
        shift, m = far['mean_claim'] - far['mean_truth'], C.mean(1, keepdims=True)
        claims = {'сама': [C], 'минус сдвиг': [C - shift], 'стянутая': [m - shift + far['slope_truth'] * (C - m)]}
        g = out[s] = dict(tasks=len(C), moments=near, k={})
        D = {}
        for k in range(1, 9):
            tr, cl, sq = curve_group([C], claims, Y, k)
            D[k] = cl['сама'] - tr
            g['k'][k] = dict(truth=float(tr.mean()), self_deception={n: boot(v - tr, rng) for n, v in cl.items()}, rmse={n: float(v.mean() ** .5) for n, v in sq.items()},
                             formula=shift + KAPPA[k] * near['sigma'] * (1 - far['slope_truth']))
        g['growth_1_to_8'] = boot(D[8] - D[1], rng)
    return out


def votes():
    rng = np.random.default_rng(20270103)
    best = {}
    for s in ('main', 'rep'):
        for t, v in json.load(open(P(f'experiments/2026-10-28_SCORE-01/truth/{s}.json')))['tasks'].items():
            best[t] = v['best']
    out = {}
    for s in ('main', 'rep'):
        f = P(f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.jsonl')
        if not os.path.exists(f):
            out[s] = 'файла нет'
            continue
        V = {}
        for line in open(f):
            r = json.loads(line)
            if r['error'] is None and r['task'] in best:
                V.setdefault(r['arm'], {}).setdefault(r['task'], []).append(r['choice'])
        for arm, by in V.items():
            full = max(len(v) for v in by.values())
            by = {t: np.array(v) for t, v in by.items() if len(v) == full}
            for n in [x for x in (1, 2, 3, 4, 6, 12) if x <= full]:
                own, rest, hit = [], [], []
                for t, v in by.items():
                    R = 400
                    ix = np.argsort(rng.random((R, full)), 1)
                    a, b = v[ix[:, :n]], v[ix[:, n:]]
                    cnt = np.stack([(a == j).sum(1) for j in range(8)], 1)
                    j = (cnt + 1e-6 * rng.random(cnt.shape)).argmax(1)
                    ok = cnt.max(1) > 0                      # все голоса — отказ: выбора нет, попытку пропускаем
                    if not ok.any():
                        continue
                    own.append((cnt.max(1) / n)[ok].mean())
                    hit.append((j == best[t])[ok].mean())
                    rest.append(((b == j[:, None]).mean(1))[ok].mean() if full > n else np.nan)
                own, rest, hit = map(np.array, (own, rest, hit))
                d = dict(tasks=len(own), claim=float(own.mean()), hit=float(hit.mean()), self_deception=boot(own - hit, rng))
                if full - n >= 2:
                    d.update(random_part=boot(own - rest, rng), common_part=boot(rest - hit, rng))
                out.setdefault(f'{s}|{arm}', {'votes': full, 'n': {}})['n'][n] = d
    return out


def cmd_curve(dst):
    t0 = time.time()
    json.dump(dict(score=curves(), claims=own_claims(), votes=votes(), seconds=time.time() - t0), open(dst, 'w'), ensure_ascii=False)


# ───────────────────────── заглушки ─────────────────────────
def selftest():
    rng = np.random.default_rng(1)
    bad = []

    def ok(name, cond, info=''):
        print(('да ' if cond else 'НЕТ'), name, info)
        if not cond:
            bad.append(name)
    for k, v in ((2, 1 / math.sqrt(math.pi)), (3, 1.5 / math.sqrt(math.pi)), (4, 1.02938)):
        e = emax(np.eye(k), rng, 400000)
        ok(f'E max {k} независимых', abs(e - v) < 0.004, f'{e:.4f} против {v:.4f}')
    A = rng.standard_normal((3, 5))
    C = A @ A.T
    d = [math.sqrt(C[i, i] + C[j, j] - 2 * C[i, j]) for i, j in ((0, 1), (1, 2), (2, 0))]
    e = emax(C, rng, 400000)
    ok('полупериметр равен E max трёх', abs(e - sum(d) / 2 / S2P) < 0.01, f'{e:.4f} против {sum(d) / 2 / S2P:.4f}')
    # точное среднее по группе против полного перебора перестановок на маленькой таблице
    worst = 0
    for trial in range(6):
        D = rng.choice([0, -100, 10, 1, NC], size=(5, 4), p=[.35, .3, .15, .1, .1])
        D = np.where(D == NC, NC + np.arange(4), D)
        s = np.array([0, 0, 0, 1, 1])
        wr = (D != 0) & (D < NC)
        gr = [(k, np.flatnonzero((s == q) & wr[:, k])) for q in (0, 1) for k in range(4)]
        gr = [(k, g) for k, g in gr if len(g) > 1]
        vals = []
        for combo in itertools.product(*[list(itertools.permutations(range(len(g)))) for _, g in gr]):
            E = D.copy()
            for (k, g), p in zip(gr, combo):
                E[g, k] = D[g[list(p)], k]
            vals.append(f_major(E).mean())
        worst = max(worst, abs(np.mean(vals) - f0_exact(D, s)))
    ok('среднее по группе = полный перебор (6 таблиц)', worst < 1e-12, f'{worst:.1e}')
    q = [{1: .5, 2: .3, 3: .2}, {1: .2, 2: .8}, {1: .6, 3: .4}, {2: .5, 1: .5}, {3: .1, 1: .9}]
    for c in (2, 3, 4):
        b = 0.0
        for v in itertools.product(*[x.items() for x in q]):
            ks = [a for a, _ in v]
            if max(ks.count(z) for z in ks) >= c:
                b += math.prod(w for _, w in v)
        ok(f'P(ответ назван ≥ {c} раз) у пяти голов', abs(b - p_some(q, c)) < 1e-12, f'{b:.6f}')
    # судья: чистый шум — вся добавка случайная; уверенный без шума — вся общая
    n, R = 4000, {}
    lab = np.zeros((n, 8))
    for i in range(n):
        lab[i, rng.permutation(8)[:4]] = 1
    for kind in ('шум', 'самоуверенность'):
        if kind == 'шум':                                    # каждый вызов — верная вероятность 0,5 плюс свой шум
            a, b = .5 + .2 * rng.standard_normal((n, 8)), .5 + .2 * rng.standard_normal((n, 8))
        else:                                                # оба вызова одинаковы и врут одинаково
            a = .5 + .2 * rng.standard_normal((n, 8))
            b = a
        hit, cl, _ = curve_group([a, b], {'сама': [a, b], 'ещё раз': [b, a]}, lab, 8)
        R[kind] = ((cl['сама'] - cl['ещё раз']).mean(), (cl['ещё раз'] - hit).mean())
    e8 = 1.4236 * .2
    ok('чистый шум: случайная часть 0,285, общая 0', abs(R['шум'][0] - e8) < .01 and abs(R['шум'][1]) < .02, str(np.round(R['шум'], 3)))
    ok('одинаковый обман: случайная 0, общая 0,285', abs(R['самоуверенность'][0]) < 1e-12 and abs(R['самоуверенность'][1] - e8) < .03, str(np.round(R['самоуверенность'], 3)))
    ok('κ 2, 3, 8', abs(KAPPA[2] - 1 / math.sqrt(math.pi)) < 1e-6 and abs(KAPPA[3] - 1.5 / math.sqrt(math.pi)) < 1e-6 and abs(KAPPA[8] - 1.4236) < 1e-4)
    # мир с известным наклоном: правда = 0,5 + 0,3·(заявка − 0,6) + шум, заявка смещена на 0,1
    p = .6 + .2 * rng.standard_normal((20000, 8))
    y = .5 + .3 * (p - .6) + .1 * rng.standard_normal(p.shape)
    mo = moments([p], [p], y)
    hit, cl, _ = curve_group([p], {'сама': [p]}, y, 8)
    want = mo['mean_claim'] - .5 + KAPPA[8] * mo['sigma'] * (1 - mo['slope_truth'])
    ok('формула: сдвиг + κσ(1 − наклон)', abs(mo['slope_truth'] - .3) < .01 and abs((cl['сама'] - hit).mean() - want) < .005, f"{(cl['сама'] - hit).mean():.3f} против {want:.3f}")
    w = pick(np.array([[.9, .9, .1, 0, 0, 0, 0, 0]]), [tuple(range(8)), (2, 3)])
    ok('ничья делится поровну', np.allclose(w[0, 0, :2], .5) and w[0, 1, 2] == 1)
    # граница C′: согласованная ошибка видна как потолок, точность не выше
    D = np.array([[0, -100], [0, -100], [-100, -100], [5, 0]])
    c = mode_share(D)
    ok('C′ не меньше точности', c[0] == .5 and c[1] == .75 and ((D == 0).mean(0) <= c).all(), str(c))
    # М-03: чистый шум — отношение провалов около цены модели к цене клетки
    X = np.array(list(itertools.product([-1, 1], repeat=6)), float)
    X = np.c_[X, X[:, 0] * X[:, 1] * X[:, 2], X[:, 2] * X[:, 3] * X[:, 4]]
    r = [m03(rng.standard_normal((9, 64)), X) for _ in range(300)]
    r = sum(x['model_fall'] for x in r) / sum(x['cell_fall'] for x in r)
    ok('М-03 на чистом шуме: отношение 0,798/2,344 = 0,34', abs(r - .34) < .03, f'{r:.3f}')
    print('не прошло:', len(bad))
    return 1 if bad else 0


def show(d):
    a, b = json.load(open(f'{d}/rows.json')), json.load(open(f'{d}/curve.json'))
    f = lambda x: f'{x:.3f}'
    for name in SETS:
        R = [r for r in a['rows'] if r['set'] == name]
        cells = [(r['env'], c) for r in R for c in r['m01']]
        over = [e for e, c in cells if c['over'] > c['W'] + 2 * c['se']]
        overU = [e for e, c in cells if c['over'] > c['U'] + 2 * c['se']]
        print(f"[{name}] сред {len(R)}, голов {R[0]['H']}. М-01: выше W {len(over)} из {len(cells)} {over}, выше U {len(overU)};",
              'завышение/W по n:', {n: f(np.median([c['over'] / c['W'] for _, c in cells if c['n'] == n])) for n in (16, 64, 256)})
        q = np.array([x for r in R for x in r['m02']])
        print(f"   М-02: троек {len(q)}, медиана {f(np.median(q[:, 0] / q[:, 1]))} [{f((q[:, 0] / q[:, 1]).min())}; {f((q[:, 0] / q[:, 1]).max())}]")
        w = np.array([r['m04']['W'] for r in R]).mean(0)
        s = np.array([r['m04']['sel'] for r in R]).mean(0)
        print(f"   М-04: W со смесями/голов {w[1] / w[0]:.4f}, с большинствами {f(w[2] / w[0])}; самообман {np.round(s[:, 0], 4).tolist()}, точность выбранного {np.round(s[:, 1], 3).tolist()}")
        for k in sorted({x[0] for r in R for x in r['m08']}):
            z = np.array([x[1:] for r in R for x in r['m08'] if x[0] == k]).sum(0)
            print(f"   М-08, k={k}: сумма завышений / W {f(z[0] / z[1])}, / «k независимых» {f(z[0] / z[2])}, / «эффективное число» {f(z[0] / z[3])}")
        for i, n in enumerate((16, 64, 256)):
            rl = [r['rules'][i] for r in R]
            print(f'   правила заявки, n={n}:', {k: (f(np.mean([x['bias'][k] for x in rl])), f(np.mean([x['rmse'][k] for x in rl]))) for k in rl[0]['bias']})
    for r in a['m06']:
        print('М-06', r['set'], 'нарушений', r['violations'], 'из', r['pairs'], '| лучшая:', {k: round(v, 4) for k, v in r['лучшая'].items()}, '| все:', {k: round(v, 4) for k, v in r['все'].items()})
    for r in a['m07']:
        print('М-07', r['set'], r['env'], f"F0 точно {r['F0']:.4f}, случайно {r['mc']:.4f} (z {r['z']:+.2f}); время {r['t_exact'] * 1000:.0f} мс против {r['t_mc'] * 1000:.0f}; ст. откл. {r['sd_exact']:.4f} против {r['sd_mc10']:.4f}; информативных {f(r['informative'])}")
    for k in ('seen', 'new'):
        print('М-05', k, {s: (round(v['boot_over_half'], 3), None if v['quarter_over_half'] is None else round(v['quarter_over_half'], 2)) for s, v in a['m05'][k].items()})
    print('М-03', {k: (round(v, 4) if isinstance(v, float) else v) for k, v in a['m03'].items()}, '| секунд', round(a['seconds']))
    g = lambda v: f'{v[0]:+.3f}' + ('' if v[1] is None else f' [{v[1]:+.3f}; {v[2]:+.3f}]')
    for key, r in b['score'].items():
        print(f"== {key}, задач {r['tasks']}; рост самообмана от k=1 до 8: {g(r['growth_1_to_8'])}")
        print('   три числа судьи:', {k: round(v, 3) for k, v in r['moments'].items()})
        for k, v in r['k'].items():
            print(f"  k={k}: попаданий {f(v['hit'][0])} | формула {v['formula']:+.3f}, случайная часть по формуле {v['formula_random']:+.3f} | самообман", {n: g(x) for n, x in v['self_deception'].items()}, '| случайная', g(v['random_part']), '| общая', g(v['common_part']),
                  '| холостой', g(v['blank']) if 'blank' in v else '—', '| Брайер', {n: f(x) for n, x in v['brier'].items()})
    for key, r in b['claims'].items():
        print(f"== заявки исполнителя {key}, задач {r['tasks']}; рост от k=1 до 8: {[round(x) for x in r['growth_1_to_8']]}; три числа:", {k: round(v, 3) for k, v in r['moments'].items()})
        for k, v in r['k'].items():
            print(f"  k={k}: формула {v['formula']:+.0f} | завышение", {n: [round(t) for t in x] for n, x in v['self_deception'].items()}, '| корень из среднего квадрата ошибки', {n: round(x) for n, x in v['rmse'].items()})
    for key, r in b['votes'].items():
        if isinstance(r, str):
            print(key, r)
            continue
        print(f"== голоса {key}, всего голосов {r['votes']}")
        for n, v in r['n'].items():
            print(f"  n={n}: заявка {f(v['claim'])}, лучший план {f(v['hit'])}, самообман {g(v['self_deception'])}", '| случайная ' + g(v['random_part']) + ' | общая ' + g(v['common_part']) if 'random_part' in v else '')


def expect(d):
    """Исходы ожиданий PLAN.md — только по json, без суждения."""
    a, b = json.load(open(f'{d}/rows.json')), json.load(open(f'{d}/curve.json'))
    by = {n: [r for r in a['rows'] if r['set'] == n] for n in SETS}
    new = by['others2'] + by['others4']
    hi = sum(c['over'] > c['W'] + 2 * c['se'] for r in new for c in r['m01'])
    q = np.array([x for r in by['others4'] for x in r['m02']])
    w = np.array([r['m04']['W'] for r in by['others4']]).mean(0)
    m5 = a['m05']['new']
    m6 = {r['set']: r for r in a['m06']}
    m7 = [r for r in a['m07'] if r['set'] == 'others2']
    m8 = {k: np.array([x[1:] for r in by['others4'] for x in r['m08'] if x[0] == k]).sum(0) for k in (4, 5, 6, 7)}
    rm = [{k: float(np.mean([r['rules'][i]['rmse'][k] for r in new])) for k in new[0]['rules'][0]['rmse']} for i in range(3)]
    bi = {k: abs(float(np.mean([r['rules'][0]['bias'][k] for r in new]))) for k in rm[0]}
    G = b['score']
    last = {g: G[g]['k']['8'] for g in G}
    D = {g: last[g]['self_deception'] for g in G}
    hk, op = [g for g in G if g.endswith('haiku')], [g for g in G if g.endswith('opus')]
    V = {s: b['votes'][f'{s}|B_blind']['n'] for s in ('main', 'rep')}
    C = b['claims']
    return [
        ('А1', hi <= 1), ('А2', bool(.95 <= np.median(q[:, 0] / q[:, 1]) <= 1.05)), ('А3', a['m03']['ratio'] < .6),
        ('А4', bool(.98 <= w[1] / w[0] <= 1.02 and w[2] / w[0] > 1.10)),
        ('А5', sum(.9 <= v['boot_over_half'] <= 1.1 for v in m5.values()) >= 7), ('А5б', 2.8 <= m5['R2 wc CONF']['quarter_over_half'] <= 3.2),
        ('А6', all(m6[n]['violations'] == 0 and m6[n]['лучшая']['cut'] >= .3 for n in ('pythia_new', 'others2'))),
        ('А7', all(abs(r['z']) <= 3 and r['sd_exact'] <= r['sd_mc10'] for r in m7)),
        ('А8', bool(all(.95 <= z[0] / z[1] <= 1.05 and min(abs(z[0] / z[2] - 1), abs(z[0] / z[3] - 1)) > abs(z[0] / z[1] - 1) for z in m8.values()))),
        ('А9', all(x['минус W'] > x['бутстреп'] for x in rm)), ('А10', min(bi, key=bi.get) == 'половины' and rm[0]['половины'] > rm[0]['как есть']),
        ('Б1', all(G[g]['growth_1_to_8'][1] > 0 for g in G)), ('Б2', all(.15 <= D[g]['сама'][0] <= .35 for g in hk)),
        ('Б3', all(last[g]['random_part'][0] > last[g]['common_part'][0] for g in hk)), ('Б4', all(last[g]['random_part'][0] > last[g]['common_part'][0] for g in op)),
        ('Б5', all(abs(last[g]['formula'] - D[g]['сама'][0]) <= .06 for g in G)), ('Б6', all(abs(last[g]['formula_random'] - last[g]['random_part'][0]) <= .03 for g in G)),
        ('Б7', all(abs(D[g]['стянутая'][0]) <= .06 for g in G)), ('Б8', all(last[g]['brier']['одно число'] < last[g]['brier']['сама'] for g in G)),
        ('Б9', all(last[g]['brier']['стянутая'] < last[g]['brier']['одно число'] for g in G)),
        ('Б10', all(abs(D[g]['другая голова'][0]) < abs(D[g]['сама'][0]) / 2 for g in hk)), ('Б10б', all(abs(D[g]['другая голова'][0]) < abs(D[g]['сама'][0]) / 2 for g in op)),
        ('Б11', all(G[g]['k'][str(k)]['random_part'][0] <= 2 * G[g]['k'][str(k)]['blank'][0] for g in hk for k in range(2, 9))),
        ('Б12', all(V[s]['12']['self_deception'][1] > 0 for s in V)), ('Б13', all(V[s]['6']['common_part'][0] > V[s]['6']['random_part'][0] for s in V)),
        ('Б14', all(C[s]['growth_1_to_8'][1] > 0 for s in C)),
        ('Б15', all(abs(C[s]['k']['8']['formula'] - C[s]['k']['8']['self_deception']['сама'][0]) <= .2 * abs(C[s]['k']['8']['self_deception']['сама'][0]) for s in C)),
    ]


if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'selftest':
        sys.exit(selftest())
    elif c == 'rows':
        cmd_rows(sys.argv[2])
    elif c == 'curve':
        cmd_curve(sys.argv[2])
    elif c == 'show':
        show(sys.argv[2])
        print('ожидания:', ', '.join(f'{k} {int(bool(v))}' for k, v in expect(sys.argv[2])))
    else:
        print(__doc__)
