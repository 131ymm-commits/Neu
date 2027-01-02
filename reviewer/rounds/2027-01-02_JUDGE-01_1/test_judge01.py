"""Проверка judge01.py на выдуманном мире: blind → truth → open → expect против независимого счёта. Настоящие данные не читаются.
Независимый проверяющий, JUDGE-01, раунд 1. Запуск: python3 test_judge01.py [путь к judge01.py]; по умолчанию — judge01.py рядом."""
import contextlib
import importlib.util
import io
import itertools
import json
import math
import os
import sys
import tempfile

import numpy as np

PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'judge01.py')
bad = []


def ok(name, cond, info=''):
    print('да ' if cond else 'НЕТ', name, info)
    if not cond:
        bad.append(name)


def near(a, b, tol=1e-9):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return a.shape == b.shape and bool(np.all(np.abs(a - b) <= tol))


def curve(C, Y):
    """Заявка и правда выбранного перебором всех наборов, ничьи поровну."""
    n, m = C.shape
    cl, ht = np.zeros((n, m)), np.zeros((n, m))
    for i in range(n):
        for k in range(1, m + 1):
            sets = list(itertools.combinations(range(m), k))
            for s in sets:
                top = max(C[i, x] for x in s)
                who = [x for x in s if C[i, x] == top]
                cl[i, k - 1] += top / len(sets)
                ht[i, k - 1] += sum(Y[i, x] for x in who) / len(who) / len(sets)
    return cl, ht


def line(C, Y, G):
    a = b = 0.0
    for c, y, g in zip(C, Y, G):
        for v in set(g):
            w = [x for x in range(len(c)) if g[x] == v]
            mc, my = sum(c[x] for x in w) / len(w), sum(y[x] for x in w) / len(w)
            a += sum((c[x] - mc) * (y[x] - my) for x in w)
            b += sum((c[x] - mc) ** 2 for x in w)
    return a / b


def majority(recs, n):
    """Поточечное большинство: голоса, затем сумма уверенностей, затем меньшее значение."""
    good = [r for r in recs if r]
    if not good:
        return None
    return [min({r['values'][p] for r in good}, key=lambda v: (-sum(r['values'][p] == v for r in good), -sum(r['confidence'] for r in good if r['values'][p] == v), v)) for p in range(n)]


def verdict(m, sd):
    lo, hi = m - 1.96 * sd, m + 1.96 * sd
    zero = lo <= 0 <= hi
    return 'не переносится' if not zero and abs(m) >= .05 else 'переносится' if zero and lo > -.10 and hi < .10 else 'не решено'


def units(j):
    ok('доля — отношение средних, а не среднее отношений', abs(j.fulfilled(np.array([[0, .1], [0, .3]]), np.array([[0, .1], [0, 0.]]), 2) - .25) < 1e-12)
    ok('наклон внутри метки: разброс вокруг среднего метки', abs(j.slope([[.1, .2, .8, .9]], [[0, 1, 0, 1]], [[0, 0, 1, 1]]) - 10) < 1e-9)
    want = {(-.08, .05): 'не решено', (.08, .05): 'не решено', (-.047, .005): 'не решено', (.047, .005): 'не решено', (-.051, .01): 'не переносится', (.051, .01): 'не переносится',
            (.055, .03): 'не решено', (-.03, .03): 'переносится', (.03, .03): 'переносится', (-.15, .03): 'не переносится'}
    got = {z: j.read(*z) for z in want}
    ok('правило чтения с обеих сторон', got == want, {z: v for z, v in got.items() if v != want[z]} or '')
    rng = np.random.default_rng(3)
    one = lambda x: np.stack([np.zeros(len(x)), x], 1)  # noqa: E731
    lift = rng.uniform(.1, .5, 40)
    flat = one(np.full(30, .4)), one(np.full(30, .2)), ['a'] * 30
    ok('бутстреп: заявка и правда — одна и та же выборка задач', j.boot_miss(one(lift), one(lift / 2), *flat, 2, 2, rng, 300) < 1e-9)
    hl, hg, half = rng.uniform(.2, .4, 40), np.concatenate([rng.normal(.35, .1, 25), rng.normal(-.1, .1, 15)]), ['main'] * 25 + ['rep'] * 15
    sd = j.boot_miss(one(np.full(20, .25)), one(np.full(20, .1)), one(hl), one(hg), half, 2, 2, rng, 6000)
    wa, wb = rng.multinomial(25, [1 / 25] * 25, 40000), rng.multinomial(15, [1 / 15] * 15, 40000)
    ref = np.std((wa @ hg[:25] + wb @ hg[25:]) / (wa @ hl[:25] + wb @ hl[25:]) * .25)
    ok('бутстреп: склад — внутри половин', abs(sd / ref - 1) < .06, f'{sd:.5f} против {ref:.5f}')


def world(cvo, rng, n=48):
    """Задачи f = a·x + c в формате CVO-01: верный список, три неверных, пустые ответы, ответы не той длины, ничьи заявок."""
    items, answers, truth = [], [], []
    for t in range(n):
        a, c = int(rng.integers(2, 4)), int(rng.integers(1, 10))
        xs = [int(x) for x in rng.choice(np.arange(-40, 41), 12, replace=False)]
        right = [a * x + c for x in xs[8:]]
        lists = [right, [right[0] + 1] + right[1:], right[:-1] + [right[-1] - 2], [v + 5 for v in right]]
        forms = [f'{a}*x + {c}', f'{a}*x + {c + 1}', '((', '']
        seen = {}

        def rec(key):
            q, v, f = rng.random(), int(rng.choice(4, p=[.5, .2, .2, .1])), int(rng.choice(4, p=[.5, .3, .1, .1]))
            conf = round(float(np.clip(.35 + .3 * (v == 0) + .25 * rng.standard_normal(), 0, 1)), 1)
            if q < .07:
                seen[key] = (None, 0.0, 0, 0)
                return dict(ok=False, data=None) if q < .04 else dict(ok=True, data=dict(formula=forms[0], values=right[:3], confidence=.9, note=''))
            seen[key] = (dict(values=lists[v], confidence=conf), conf, int(f == 0), int(v == 0))
            return dict(ok=True, data=dict(formula=forms[f], values=lists[v], confidence=conf, note=''))
        ans = dict(id=f't{t}', SK=[rec(z) for z in range(6)], C=dict(r1={h: rec(h) for h in cvo.HEADS}))
        items.append(dict(id=f't{t}', T='T5', seed=t, public=dict(examples=[[x, a * x + c] for x in xs[:8]], queries=xs[8:]),
                          secret=dict(truth=right, far=[False, False, False, True], grid=xs, grid_y=[a * x + c for x in xs])))
        answers.append(ans)
        truth.append({name: [seen[z] for z in keys] for name, keys in (('SK', range(6)), ('R1', list(cvo.HEADS)))})
    return items, answers, truth


def chain(j, t):
    cvo, rng = j.load_cvo(), np.random.default_rng(11)
    items, answers, truth = world(cvo, rng)
    full, bare = [], []
    for p, s in enumerate((slice(0, 30), slice(30, None))):
        for box, it, an in ((full, items[s], [dict(a, A=dict(ok=True, data=dict(values=i['secret']['truth'], confidence=1.0, note=''))) for a, i in zip(answers[s], items[s])]),
                            (bare, [{k: v for k, v in i.items() if k != 'secret'} for i in items[s]], answers[s])):
            d = os.path.join(t, f'{"full" if box is full else "bare"}{p}')
            os.mkdir(d)
            json.dump(dict(items=it), open(os.path.join(d, 'items.json'), 'w'))
            json.dump(dict(answers=an), open(os.path.join(d, 'answers.json'), 'w'))
            box.append(d)
    fb, fh, fo = (os.path.join(t, x) for x in ('b.json', 'h.json', 'o.json'))
    with contextlib.redirect_stdout(io.StringIO()):
        j.cmd_blind(fb, bare)
        j.cmd_blind(fb + '2', full)
    ok('без правды и без ветви A — тот же слепой файл', open(fb).read() == open(fb + '2').read())
    b = json.load(open(fb))
    Y = j.truth(b['rows'], full)
    back = j.truth(b['rows'][::-1], full)
    ref = {}
    for name in ('SK', 'R1'):
        C, F, T = (np.array([[z[q] for z in r[name]] for r in truth], float) for q in (1, 2, 3))
        maj = [majority([z[0] for z in r[name]], 4) for r in truth]
        G = np.array([[float(bool(z[0]) and z[0]['values'] == m) for z in r[name]] for r, m in zip(truth, maj)])
        ref[name] = dict(C=C, F=F, T=T, G=G)
        ok(f'{name}: заявки, сверка, согласие', near([r[name]['claim'] for r in b['rows']], C) and near([r[name]['fit'] for r in b['rows']], F) and near([r[name]['agree'] for r in b['rows']], G))
        ok(f'{name}: правда по задачам и головам, в порядке строк', near(Y[name], T) and near(back[name], T[::-1]))
        for z, e in (('agree', G), ('fit', F)):
            cl, ht = curve(C, e)
            ok(f'{name}: слепая кривая заявки и завышение по «{z}»', near(b[name]['claim'], cl.mean(0)) and near(b[name][f'over_{z}'], (cl - ht).mean(0)))
    # выдуманный склад: половины с разной долей
    half = ['main'] * 25 + ['rep'] * 15
    hc = .5 + np.cumsum(np.concatenate([np.zeros((40, 1)), rng.uniform(.02, .08, (40, 7))], 1), 1)
    hh = .5 + (hc - .5) * np.array([.6 if g == 'main' else .1 for g in half])[:, None] * np.linspace(1.3, .7, 8) + np.concatenate([np.zeros((40, 1)), rng.normal(0, .15, (40, 7))], 1)
    share = {k: float((hh[:, k - 1] - hh[:, 0]).sum() / (hc[:, k - 1] - hc[:, 0]).sum()) for k in range(2, 9)}
    json.dump(dict(tasks=40, claim=hc.mean(0).tolist(), hit=hh.mean(0).tolist(), fulfilled=share, per_task=dict(claim=hc.tolist(), hit=hh.tolist(), half=half)), open(fh, 'w'))
    with contextlib.redirect_stdout(io.StringIO()):
        j.cmd_open(fb, fh, fo, Y)
    o, n = json.load(open(fo)), len(truth)
    for name, kk in (('SK', 6), ('R1', 4)):
        d, C, T, F, G = o[name], *(ref[name][z] for z in 'CTFG')
        cl, ht = curve(C, T)
        over, lift, gain = cl - ht, cl[:, kk - 1] - cl[:, 0], ht[:, kk - 1] - ht[:, 0]
        m = share[kk] * lift.mean() - gain.mean()
        ok(f'{name}: кривые, доля, промах', near(d['claim'], cl.mean(0)) and near(d['hit'], ht.mean(0)) and near(d['miss'], m) and near(d['home_fulfilled'], share[kk]) and d['k'] == kk
           and near([d['fulfilled'][str(k)] for k in range(2, kk + 1)], [(ht[:, k - 1] - ht[:, 0]).sum() / (cl[:, k - 1] - cl[:, 0]).sum() for k in range(2, kk + 1)]))
        w = rng.multinomial(n, [1 / n] * n, 30000) / n
        wa, wb = rng.multinomial(25, [1 / 25] * 25, 30000), rng.multinomial(15, [1 / 15] * 15, 30000)
        gl, gg = hc[:, kk - 1] - hc[:, 0], hh[:, kk - 1] - hh[:, 0]
        sd = np.std((wa @ gg[:25] + wb @ gg[25:]) / (wa @ gl[:25] + wb @ gl[25:]) * (w @ lift) - w @ gain)
        ok(f'{name}: разброс промаха, интервал, чтение', abs(d['sd'] / sd - 1) < .07 and near([d['lo'], d['hi']], [d['miss'] - 1.96 * d['sd'], d['miss'] + 1.96 * d['sd']]) and d['read'] == verdict(d['miss'], d['sd']), f"{d['sd']:.4f} против {sd:.4f}")
        ok(f'{name}: завышение по k и его разброс', near([x[0] for x in d['over']], over.mean(0)) and near([x[1] / (s / math.sqrt(n)) for x, s in zip(d['over'], over.std(0))], np.ones(kk), .07))
        fs = np.std((w @ gain) / (w @ lift))
        ok(f'{name}: разброс доли', abs(d['fulfilled_sd'] / fs - 1) < .08, f"{d['fulfilled_sd']:.4f} против {fs:.4f}")
        ok(f'{name}: наклоны', near([d['slope'], d['slope_same_fit']], [line(C, T, np.zeros(C.shape)), line(C, T, F)]))
        ok(f'{name}: описательные', d['mixed'] == sum(0 < r.sum() < kk for r in T) and near([d['any_right'], d['wrong_claim'], d['right_claim']], [np.mean([r.any() for r in T]), C[T == 0].mean(), C[T == 1].mean()]))
        s1 = np.std(over[:, kk - 1], ddof=1)
        ok(f'{name}: свои задачи', near([d['over_task_sd'], d['own16'], d['own_n_005']], [s1, s1 / math.sqrt(16), math.ceil(s1 ** 2 / .0025)]))
        for z, e in (('agree', G), ('fit', F)):
            eh = curve(C, e)[1]
            ok(f'{name}: замена правды «{z}»', near(d[f'over_{z}'], (cl - eh).mean(0)) and near([x[0] for x in d[f'error_{z}']], (cl - eh).mean(0) - over.mean(0)))
        e = []
        for _ in range(3000):
            q = rng.permutation(n)
            a, c = q[:n // 2], q[n // 2:]
            sa = gain[a].sum() / lift[a].sum()
            e.append([sa * (cl[c, k] - cl[c, 0]).mean() - (ht[c, k] - ht[c, 0]).mean() for k in range(1, kk)])
        fe = np.sqrt(np.mean(np.square(e), 0))
        ok(f'{name}: форма на другой половине', near(np.array(d['form_error']) / fe, np.ones(kk - 1), .15))
        if 'form_gap' in d:
            gp = [(w @ (ht[:, k] - ht[:, 0]) - (w @ gain) / (w @ lift) * (w @ (cl[:, k] - cl[:, 0]))) for k in range(1, kk - 1)]
            ok(f'{name}: отклонение формы', near([x[0] for x in d['form_gap']], [(ht[:, k] - ht[:, 0]).mean() - gain.mean() / lift.mean() * (cl[:, k] - cl[:, 0]).mean() for k in range(1, kk - 1)])
               and near([x[1] / np.std(g) for x, g in zip(d['form_gap'], gp)], np.ones(kk - 2), .12))
    # правда линейна по заявке точно: доля 0,5 у любой выборки задач, форма без ошибки
    with contextlib.redirect_stdout(io.StringIO()):
        j.cmd_open(fb, fh, fo + '2', {z: .2 + .5 * ref[z]['C'] for z in ref})
    o2 = json.load(open(fo + '2'))
    ok('линейная правда: доля 0,5, её разброс 0, ошибка формы 0', all(near([o2[z]['fulfilled_sd'], o2[z]['fulfilled'][str(k)], o2[z]['slope'], max(o2[z]['form_error'])], [0, .5, .5, 0]) for z, k in (('SK', 6), ('R1', 4))))
    C, T = ref['SK']['C'], ref['SK']['T']
    good = [[z[1] for z in r['SK'] if z[0]] for r in truth]
    ok('сверка с напечатанным: средняя заявка — по годным ответам, как в analyze_cvo.py', near(o['check']['all_claim'], np.mean([np.mean(g) if g else 0 for g in good])), f"{o['check']['all_claim']:.4f}")
    ok('сверка с напечатанным: первый проход', near([o['check'][z] for z in ('first_solved', 'first_claim', 'all_solved', 'first_over', 'first_brier')],
       [T[:, 0].sum(), C[:, 0].mean(), T.mean(), (C[:, 0] * (1 - T[:, 0])).mean(), (C[:, 0] ** 2 * (1 - T[:, 0]) + (1 - C[:, 0]) ** 2 * T[:, 0]).mean()]))
    cl, ht = curve(C, T)
    lift, over = cl[:, 5].mean() - cl[:, 0].mean(), (cl - ht)[:, 5].mean()
    said = {'склад': j.SHIFT + (1 - share[6]) * lift, 'как на складе': (hc - hh)[:, 5].mean(), 'верить заявке': 0, 'один сдвиг': j.SHIFT, 'весь отбор — шум': j.SHIFT + lift,
            'согласие с большинством': (cl - curve(C, ref['SK']['G'])[1])[:, 5].mean(), 'сверка с примерами': (cl - curve(C, ref['SK']['F'])[1])[:, 5].mean(),
            'всё со склада, и сдвиг': (hc - hh)[:, 0].mean() + (1 - share[6]) * lift, 'наклон первого прохода': j.SHIFT + (1 - getattr(j, 'FIRST', 0)) * lift}
    f = o['forecasts']
    ok('прогнозы и их ошибки', set(f) <= set(said) and len(f) >= 7 and all(near([f[k]['said'], f[k]['error']], [said[k], said[k] - over]) for k in f))


def expectations(j, t):
    base = dict(SK=dict(claim=[.63, .7, .75, .8, .85, .88], fulfilled={'4': .2, '6': .8}, read='не переносится', miss=-.15, over=[[.3, .02]] * 5 + [[-.03, .02]], own16=.05, slope=1.0, slope_same_fit=.3,
                        form_error=[.01, .02, .03, .04, .045]), R1=dict(fulfilled={'4': .8}),
                check=dict(first_solved=74, first_claim=.61061, all_claim=.63642, first_over=.01992, first_brier=.05641),
                forecasts={k: dict(error=e) for k, e in (('склад', .15), ('как на складе', .2), ('согласие с большинством', -.04))})
    cases = [('', None, ()), ('check.first_solved', 73, '1'), ('check.all_claim', .6309, '1'), ('check.first_over', .05, '1'), ('SK.claim', [.63] * 5 + [.98], '2'), ('SK.claim', [.63] * 5 + [.68], '2'),
             ('SK.fulfilled', {'4': .8, '6': .45}, '3'), ('SK.read', 'не решено', '4'), ('SK.miss', .15, '5'), ('SK.over', [[-.3, .02]] * 5 + [[.02, .02]], '6'), ('forecasts.как на складе', dict(error=.09), '7'),
             ('forecasts.как на складе', dict(error=-.2), ()), ('forecasts.согласие с большинством', dict(error=-.06), '8'), ('forecasts.согласие с большинством', dict(error=.06), '8'), ('forecasts.склад', dict(error=-.03), '9'),
             ('R1.fulfilled', {'4': .4}, '10'), ('SK.own16', .2, '11'), ('SK.slope_same_fit', .6, '12'), ('SK.form_error', [.01, .06, .02, .02, .02], '13')]
    wrong = []
    for path, v, flip in cases:
        d = json.loads(json.dumps(base))
        if path:
            a, b = path.split('.')
            d[a][b] = v
        json.dump(d, open(os.path.join(t, 'e.json'), 'w'))
        s = io.StringIO()
        with contextlib.redirect_stdout(s):
            j.cmd_expect(os.path.join(t, 'e.json'))
        if s.getvalue().split('\n')[:-1] != [f'Е{z} ' + ('НЕ сбылось' if flip == str(z) else 'сбылось') for z in range(1, 14)]:
            wrong.append((path, v))
    ok('ожидания: каждое меняется только от своего числа', not wrong, wrong or '')


if __name__ == '__main__':
    sp = importlib.util.spec_from_file_location('judge01', PATH)
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    units(mod)
    with tempfile.TemporaryDirectory() as tmp:
        chain(mod, tmp)
        expectations(mod, tmp)
    print('не прошло:', len(bad))
    sys.exit(1 if bad else 0)
