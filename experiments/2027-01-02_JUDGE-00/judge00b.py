#!/usr/bin/env python3
"""JUDGE-00, пост-хок: почему формула не перенеслась и сколько раз спрашивать судью. План — POSTHOC.md (коммит до счёта).

  selftest          заглушки с известным ответом
  run   ВЫХОД.json  счёт
  show  ФАЙЛ.json   таблицы и исходы ожиданий
"""
import itertools
import json
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import judge00 as J  # noqa: E402

K8 = J.KAPPA[8]


def per_task(own, lab):
    """По задачам: ковариация заявок с правдой и дисперсия заявок (среднее по вызовам), сдвиг."""
    c = lambda x, y: ((x - x.mean(1, keepdims=True)) * (y - y.mean(1, keepdims=True))).sum(1) / (x.shape[1] - 1)
    return np.mean([c(p, lab) for p in own], 0), np.mean([c(p, p) for p in own], 0), np.mean([p.mean(1) for p in own], 0) - lab.mean(1)


def three(A, V, S):
    return dict(shift=float(S.mean()), sigma=float(V.mean() ** .5), slope=float(A.mean() / V.mean()))


def formula(t, slope=None, k=8):
    return t['shift'] + J.KAPPA[k] * t['sigma'] * (1 - (t['slope'] if slope is None else slope))


def choice(choose, claim, lab, k):
    """Выбор по матрице choose, заявка из матрицы claim; по задачам: попадание, заявка, квадрат ошибки."""
    subs = list(itertools.combinations(range(8), k))
    w = J.pick(choose, subs)
    return (w * lab[:, None, :]).sum(2).mean(1), (w * claim[:, None, :]).sum(2).mean(1), (w * (claim - lab)[:, None, :] ** 2).sum(2).mean(1)


def splits(n, s, q):
    """Все пары непересекающихся наборов вызовов: s на выбор, q на заявку (q = 0 — заявка по тем же вызовам)."""
    for c in itertools.combinations(range(n), s):
        rest = [i for i in range(n) if i not in c]
        for d in (itertools.combinations(rest, q) if q else [c]):
            yield c, d


def ask(Ms, lab, s, q, k, rng, slope=None):
    """Спросить s + q раз: выбрать по среднему s вызовов, заявить среднее q других (или тех же)."""
    acc = []
    for c, d in splits(len(Ms), s, q):
        a, b = np.mean([Ms[i] for i in c], 0), np.mean([Ms[i] for i in d], 0)
        if slope is not None:
            b = .5 + slope * (b - b.mean(1, keepdims=True))
        acc.append(choice(a, b, lab, k))
    h, c, b = (np.mean([x[i] for x in acc], 0) for i in range(3))
    return dict(hit=J.boot(h, rng), self_deception=J.boot(c - h, rng), brier=float(b.mean()), claim=float(c.mean()),
                ioi=float((1 - h).mean() + max(0., (c - h).mean())))


def run(dst=None, T=None, V=True):
    rng = np.random.default_rng(20270201)
    T = T or {s: J.score_tables(s) for s in ('main', 'rep')}
    out = {'groups': {}, 'ask': {}, 'pair': {}, 'votes': {}, 'cost': {}}
    G = {}
    for s in T:
        for m in ('haiku', 'opus'):
            own = J.calls(T[s][2], m)[0]
            G[s, m] = (own, T[s][1], per_task(own, T[s][1]))
    for (s, m), (own, lab, (A, V2, S)) in G.items():
        far = three(*G['rep' if s == 'main' else 'main', m][2])
        me = three(A, V2, S)
        i = rng.integers(0, len(A), (4000, len(A)))
        sl = A[i].mean(1) / V2[i].mean(1)
        own_f = S[i].mean(1) + K8 * V2[i].mean(1) ** .5 * (1 - sl)
        r, d8 = {}, None
        for k in (1, 2, 4, 8):
            z = [choice(p, p, lab, k) for p in own]
            h, c = np.mean([x[0] for x in z], 0), np.mean([x[1] for x in z], 0)
            r[k] = dict(hit=J.boot(h, rng), self_deception=J.boot(c - h, rng), promised=float(c.mean() - np.mean(own)), real=float(h.mean() - lab.mean()),
                        formula_own=formula(me, k=k), formula_far=formula(me, far['slope'], k), gain_by_slope=J.KAPPA[k] * me['sigma'] * me['slope'])
            d8 = (h, d8) if k in (4, 8) else d8
        h8, (h4, _) = d8
        out['groups'][f'{s}|{m}'] = dict(tasks=len(A), **me, se_slope=float(sl.std()), se_formula=float(own_f.std()), far_slope=far['slope'], k=r, hit_8_minus_4=J.boot(h8 - h4, rng),
                                         # сколько задач нужно, чтобы ошибка самообмана при k = 8 из-за наклона была не больше ±0,05 (95 %)
                                         tasks_needed=math.ceil(len(A) * (1.96 * K8 * me['sigma'] * sl.std() / .05) ** 2))
    for m in ('haiku', 'opus'):
        a, b = out['groups'][f'main|{m}'], out['groups'][f'rep|{m}']
        out['pair'][m] = dict(slope_diff=a['slope'] - b['slope'], se=math.hypot(a['se_slope'], b['se_slope']))
    for s, (tasks, lab, M) in T.items():
        for m in ('haiku', 'opus'):
            Ms = [M[m, a, c] for a in J.ARMS for c in ((0, 1) if m == 'haiku' else (0,))]
            o = 'rep' if s == 'main' else 'main'
            Mo = [T[o][2][m, a, c] for a in J.ARMS for c in ((0, 1) if m == 'haiku' else (0,))]
            g = out['ask'][f'{s}|{m}'] = {}
            for n in range(1, len(Ms) + 1):
                far = three(*per_task([np.mean([Mo[i] for i in c], 0) for c in itertools.combinations(range(len(Mo)), n)], T[o][1]))
                near = three(*per_task([np.mean([Ms[i] for i in c], 0) for c in itertools.combinations(range(len(Ms)), n)], lab))
                g[f'{n}+0'] = dict(**ask(Ms, lab, n, 0, 8, rng), **near)
                g[f'{n}+0 стянутая'] = ask(Ms, lab, n, 0, 8, rng, far['slope'])
                if n > 1:
                    g[f'{n - 1}+1'] = ask(Ms, lab, n - 1, 1, 8, rng)
                if n > 2 and n % 2 == 0:
                    g[f'{n // 2}+{n // 2}'] = ask(Ms, lab, n // 2, n // 2, 8, rng)
    if V:
        out['votes'], out['cost'] = ranks(rng), costs()
    if dst:
        json.dump(out, open(dst, 'w'), ensure_ascii=False, indent=1)
    return out


def ranks(rng):
    """SELECT-01: какой по счёту план выбирают голоса (1 — лучший по правде), средние по задачам."""
    out = {}
    for s in ('main', 'rep'):
        tr = json.load(open(J.P(f'experiments/2026-10-28_SCORE-01/truth/{s}.json')))['tasks']
        by = {}
        for l in open(J.P(f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.complete.jsonl')):
            e = json.loads(l)
            if e['task'] in tr and isinstance(e.get('choice'), int) and 0 <= e['choice'] < 8:
                y = tr[e['task']]['truth']
                by.setdefault(e['arm'], {}).setdefault(e['task'], []).append(sorted(range(8), key=lambda i: -y[i]).index(e['choice']))
        for a, v in by.items():
            first = np.array([np.mean([r == 0 for r in x]) for x in v.values()])
            out[f'{s}|{a}'] = dict(tasks=len(v), best=J.boot(first, rng), ranks=[float(np.mean([np.mean([r == q for r in x]) for x in v.values()])) for q in range(8)])
    return out


def costs():
    out = {}
    for s in ('main', 'rep'):
        for m in ('haiku', 'opus'):
            R = json.load(open(J.P(f'experiments/2026-10-28_SCORE-01/evals/{s}_{m}.json')))['rows'].values()
            out[f'{s}|{m}'] = float(np.mean([r['cost'] for r in R]))
    return out


def expect(d):
    g, a, p = d['groups'], d['ask'], d['pair']
    hk = ('main|haiku', 'rep|haiku')
    return [('В1', all(.05 <= x['se_slope'] <= .12 for x in g.values())), ('В2', abs(p['opus']['slope_diff']) > 2 * p['opus']['se']),
            ('В3', all(a[x]['6+0']['self_deception'][0] < a[x]['1+0']['self_deception'][0] / 2 for x in hk)), ('В4', all(a[x]['6+0']['slope'] >= .4 for x in hk)),
            ('В5', all(abs(a[x]['5+1']['self_deception'][0]) < abs(a[x]['6+0']['self_deception'][0]) for x in hk)), ('В6', all(a[x]['5+1']['brier'] > a[x]['6+0']['brier'] for x in hk)),
            ('В7', all(g[x]['hit_8_minus_4'][2] < 0 for x in hk)), ('В8', all(a[f'{s}|haiku']['6+0']['hit'][0] > a[f'{s}|opus']['1+0']['hit'][0] for s in ('main', 'rep')))]


def show(f):
    d = json.load(open(f))
    for n, g in d['groups'].items():
        print(f"== {n}: задач {g['tasks']}, сдвиг {g['shift']:+.3f}, разброс {g['sigma']:.3f}, наклон {g['slope']:.3f} ± {g['se_slope']:.3f} (другая выборка {g['far_slope']:.3f}); нужно задач {g['tasks_needed']}; попадание k=8 минус k=4 {['%+.3f' % x for x in g['hit_8_minus_4']]}")
        for k, r in g['k'].items():
            print(f"   k={k}: обещан прирост {r['promised']:+.3f}, настоящий {r['real']:+.3f} (по наклону {r['gain_by_slope']:+.3f}) | самообман {r['self_deception'][0]:+.3f} [{r['self_deception'][1]:+.3f}; {r['self_deception'][2]:+.3f}] | формула своя {r['formula_own']:+.3f}, чужая {r['formula_far']:+.3f}")
        print(f"   промах чужой формулы {r['self_deception'][0] - r['formula_far']:+.3f} = перенос наклона {r['formula_own'] - r['formula_far']:+.3f} + форма {r['self_deception'][0] - r['formula_own']:+.3f}; ошибка формулы от выборки задач ± {g['se_formula']:.3f}")
    print('разность наклонов:', {m: f"{x['slope_diff']:+.3f} ± {x['se']:.3f}" for m, x in d['pair'].items()})
    for n, g in d['ask'].items():
        print(f'== сколько раз спрашивать, {n}, k = 8')
        for q, r in g.items():
            print(f"   {q:16s} попадание {r['hit'][0]:.3f} [{r['hit'][1]:.3f}; {r['hit'][2]:.3f}] | заявка {r['claim']:.3f} | самообман {r['self_deception'][0]:+.3f} [{r['self_deception'][1]:+.3f}; {r['self_deception'][2]:+.3f}] | Брайер {r['brier']:.3f} | ИОИ {r['ioi']:.3f}" + (f" | разброс {r['sigma']:.3f}, наклон {r['slope']:.3f}" if 'slope' in r else ''))
    for n, v in d['votes'].items():
        print(f"== голоса {n}: лучший план {v['best'][0]:.3f} [{v['best'][1]:.3f}; {v['best'][2]:.3f}] при 0,125 наугад; места 1…8: {' '.join('%.3f' % x for x in v['ranks'])}")
    print('цена вызова, $:', {k: round(v, 4) for k, v in d['cost'].items()})
    print('ожидания:', ', '.join(f'{k} {int(bool(v))}' for k, v in expect(d)))


def selftest():
    bad = 0

    def ok(name, cond, info=''):
        nonlocal bad
        bad += not cond
        print('да ' if cond else 'НЕТ', name, info)
    rng = np.random.default_rng(3)
    N = 6000
    z = rng.normal(size=(N, 8))
    lab = (np.argsort(np.argsort(-z, 1), 1) < 4).astype(float)
    # судья: линейная связь с правдой и шум вызова; наклон известен: cov(p, y) / var(p)
    call = lambda: .5 + .1 * (lab - .5) + rng.normal(size=(N, 8)) * .2
    M = {(m, a, c): call() for m in ('haiku', 'opus') for a in J.ARMS for c in (0, 1)}
    T = {s: ([0] * N, lab, M) for s in ('main', 'rep')}
    d = run(T=T, V=False)
    vy = 4 * 4 / 8 / 7                                        # дисперсия меток внутри задачи (делитель 7)
    b = .1 * vy / (.01 * vy + .04)
    g = d['groups']['main|haiku']
    ok('наклон', abs(g['slope'] - b) < .01, f"{g['slope']:.3f} против {b:.3f}")
    ok('разброс', abs(g['sigma'] - (.01 * vy + .04) ** .5) < .002)
    a = d['ask']['main|haiku']
    b6 = .1 * vy / (.01 * vy + .04 / 6)
    ok('наклон среднего шести', abs(a['6+0']['slope'] - b6) < .02, f"{a['6+0']['slope']:.3f} против {b6:.3f}")
    ok('отложенный вызов честен до наклона', abs(a['5+1']['claim'] - .5 - .1 * (a['5+1']['hit'][0] - .5)) < .006, f"{a['5+1']['claim']:.3f}")
    ok('шесть вызовов обманывают меньше одного', a['6+0']['self_deception'][0] < a['1+0']['self_deception'][0])
    ok('разбиений 5+1 шесть, 3+3 двадцать, 1+1 тридцать', [len(list(splits(6, *x))) for x in ((5, 1), (3, 3), (1, 1))] == [6, 20, 30])
    # двойное замечание: выбор по правде без шума
    h, c, q = choice(lab + 0., lab + 0., lab, 8)
    ok('судья-правда: попадание 1, самообман 0, ошибка 0', h.min() == 1 and abs(c - h).max() == 0 and q.max() == 0)
    print('не прошло:', bad)
    return bad


if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'selftest':
        sys.exit(selftest())
    elif c == 'run':
        run(sys.argv[2])
    elif c == 'show':
        show(sys.argv[2])
    else:
        print(__doc__)
