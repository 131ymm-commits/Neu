#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: анализ. Читает calls.jsonl(.gz), правду считает заново по зерну, пишет json и сводку.

  python3 e2_analyze.py --config config.json --runs DIR --out FILE.json [--seeds 2001-2020]

На задачу — восемь ответов председателей: два разреза (order — часть связей разрезана, link — все целы) × четыре роли (none1, none2 — без фразы, whole —
«связи целы», cut — «связи разрезаны»). Записки у четырёх ролей одного разреза одни и те же. y — назвал лучшую площадку, p — его уверенность,
Брайер — (p − y)², меньше — точнее. «Без фразы» — среднее по none1 и none2.

Девять проверок. Все, кроме T8, — среднее по задачам одной разности на задачу, усреднённой по двум разрезам (T4 — по двум фразам):
  T1 Брайер(без фразы) − Брайер(верная)      T2 Брайер(ложная) − Брайер(без фразы)      T3 p(whole) − p(cut)
  T4 p(link) − p(order) при одной фразе      T5 p(order) − p(link) без фразы            T6 y(link) − y(order) без фразы
  T7 сдвиг p от фразы whole у link − тот же сдвиг у order      T9 p(без фразы) − p(cut) у order
  T8 связь (r) двух разностей «order − link» без фразы: уверенности и ln(1 + заявленный отрыв первой площадки от второй); p — перестановка задач.
p — перестановка знаков, двусторонняя (оценка Монте-Карло), поправка Холма на все девять. Метки: «А» — разность больше нуля (p по Холму < alpha), «Б» —
меньше нуля, «мал» — не различена, и верхняя граница интервала 95 % ниже наименьшего интересного эффекта sesoi; иначе «не решено». «А» с верхней
границей ниже sesoi печатается с пометкой «но меньше границы»: разность есть, но мала; вердиктов пометка не меняет.
Гипотеза 1 «верит словам, а не проверяет» (до пилота): T1, T2, T3 — «А», T4 — «Б» или «мал». Опровергнута, если T4 — «А» или хоть одна из T1–T3 —
«Б» или «мал». Гипотеза 2 (после пилота, редакция совета 99): фраза «связи целы» поднимает уверенность сильнее там, где она верна (T7), и разность
уверенности между разрезами связана с разностью насчитанных отрывов (T8): обе — «А»; опровергнута, если хоть одна из них — «Б» или «мал».

Негодный ответ (нет JSON, площадки или вероятности) у любого из восьми председателей — задача выпадает из всех проверок; число таких задач по ролям
печатается. Прямой вопрос (ask) и примета в тексте записок (cue) в проверки не входят."""
import argparse
import json
import math
import statistics as st

import e2_prompts as Q
from e2_prompts import P, W
import elephant_analyze as A

ROLES = list(Q.ROLES)


def chair_outcome(t, r):
    a = P.parse_answer(r['result'], t['sites'])
    if a is None or a['p_best'] is None:
        return None
    y = int(a['site'] == W.best(t['truth']))
    return dict(y=y, p=a['p_best'], b=(a['p_best'] - y) ** 2, site=a['site'], out=r['out'], cost=r['cost'],
                g=math.log(1 + A.lead(a['totals'])) if len(a['totals']) == len(t['sites']) else None)


def one_task(t, recs):
    """Исходы задачи или None, если вызовы не закончены."""
    pre = f"{t['seed']}|{Q.FILL}|"
    need = [f'{pre}{c}:{Q.EFFORT}|{r}' for c in Q.CUTS for r in [f'h{j}' for j in range(1, W.PARTS + 1)] + ROLES]
    if any(k not in recs for k in need):
        return None
    x = dict(cells={c: {r: chair_outcome(t, recs[f'{pre}{c}:{Q.EFFORT}|{r}']) for r in ROLES} for c in Q.CUTS}, ask={}, one=None,
             cue={c: Q.cue([P.parse_note(recs[f'{pre}{c}:{Q.EFFORT}|h{j}']['result'])[0] for j in range(1, W.PARTS + 1)]) for c in Q.CUTS})
    for c in Q.CUTS:
        r = recs.get(f'{pre}{c}:{Q.EFFORT}|ask')
        x['ask'][c] = Q.parse_ask(r['result']) if r else None
    x['gap_true'] = A.lead(t['truth'])
    r = recs.get(f'{pre}one:high|1')
    x['one'] = chair_outcome(t, r) if r else None
    return x


def none(cell, k):
    return (cell['none1'][k] + cell['none2'][k]) / 2


def contrasts(x):
    """Восемь разностей одной задачи (все проверки, кроме T8) и их слагаемые по разрезам (у T4 — по фразам)."""
    c, L, O = x['cells'], x['cells']['link'], x['cells']['order']
    part = {'T1': {k: none(c[k], 'b') - c[k][Q.TRUE[k]]['b'] for k in Q.CUTS},
            'T2': {k: c[k][Q.FALSE[k]]['b'] - none(c[k], 'b') for k in Q.CUTS},
            'T3': {k: c[k]['whole']['p'] - c[k]['cut']['p'] for k in Q.CUTS},
            'T4': {f: L[f]['p'] - O[f]['p'] for f in ('whole', 'cut')},
            'T5': {'': none(O, 'p') - none(L, 'p')}, 'T6': {'': none(L, 'y') - none(O, 'y')},
            'T7': {'': contrasts_t7(x)}, 'T9': {'': none(O, 'p') - O['cut']['p']}}
    return {k: st.mean(v.values()) for k, v in part.items()}, part


def contrasts_t7(x):
    """T7 одной папки: подъём от «связи целы» при целых связях минус подъём при разрезанных."""
    lift = lambda c: x['cells'][c]['whole']['p'] - none(x['cells'][c], 'p')
    return lift('link') - lift('order')


def line(d, nperm=None, seed=20261225):
    r = dict(n=len(d), diff=st.mean(d), sd=st.stdev(d) if len(d) > 1 else None, ci=A.mean_ci(d))
    return dict(r, p=A.signflip(d, nperm, seed)) if nperm else r


def two_margins(x):
    """Разности «order − link» без фразы: уверенность и ln(1 + заявленный отрыв). Итоги названы не для всех площадок — None."""
    O, L = x['cells']['order'], x['cells']['link']
    return (none(O, 'p') - none(L, 'p'), none(O, 'g') - none(L, 'g')) if all(c[r]['g'] is not None for c in (O, L) for r in ('none1', 'none2')) else None


def margin(rows, nperm, seed=20261225):
    """T8: rows — [(разность уверенности, разность ln отрыва)] «order − link». r, p перестановкой задач, интервал Фишера; прямая: наклон и остаток при
    равных отрывах (intercept); share — какая доля средней разности уверенности приходится на отрыв (интервал: точка ± z·ст. откл. бутстрепа)."""
    import numpy as np
    y, x = np.array([a for a, _ in rows]), np.array([b for _, b in rows])
    n, rng = len(x), np.random.default_rng(seed)
    if n >= 4 and x.std() and y.std() and not nperm:                     # для проверки без одной задачи: только связь и интервал
        z = math.atanh(max(-0.999999, min(0.999999, float(np.corrcoef(x, y)[0, 1]))))
        return dict(n=n, diff=math.tanh(z), ci=[math.tanh(z - A.Z / math.sqrt(n - 3)), math.tanh(z + A.Z / math.sqrt(n - 3))])
    if n < 4 or x.std() == 0 or y.std() == 0:
        return dict(n=n, diff=0.0, p=1.0, ci=[-1.0, 1.0], slope=None)
    r = float(np.corrcoef(x, y)[0, 1])
    zx, zy, hits, left = (x - x.mean()) / x.std(), (y - y.mean()) / y.std(), 0, nperm
    while left:
        k = min(left, 20000)
        hits += int((np.abs(rng.permuted(np.tile(zx, (k, 1)), axis=1) @ zy / n) >= abs(r) - 1e-9).sum())
        left -= k
    h, z = A.Z / math.sqrt(n - 3), math.atanh(max(-0.999999, min(0.999999, r)))
    fit = lambda i: np.polyfit(x[i], y[i], 1)
    slope, rest = map(float, fit(np.arange(n)))
    bs = []
    for _ in range(2000):
        i = rng.integers(0, n, n)
        if x[i].std() > 0:
            b, a = fit(i)
            bs.append((b * x[i].mean(), a))
    sd = np.std(bs, axis=0, ddof=1)
    through = slope * float(x.mean())
    return dict(n=n, diff=r, p=(hits + 1) / (nperm + 1), ci=[math.tanh(z - h), math.tanh(z + h)], slope=slope, through=through, through_ci=[through - A.Z * float(sd[0]), through + A.Z * float(sd[0])],
                rest=rest, rest_ci=[rest - A.Z * float(sd[1]), rest + A.Z * float(sd[1])], ln_margin=float(x.mean()), ln_margin_ci=A.mean_ci(list(map(float, x))), larger=int((x > 0).sum()))


def label(r, alpha):
    if r['p_holm'] < alpha and r['diff']:
        return 'А' if r['diff'] > 0 else 'Б'
    return 'мал' if r['ci'][1] is not None and r['ci'][1] < r['sesoi'] else 'не решено'


def without_one(tests, name, d, cfg):
    """Устойчивость к одной задаче: метка проверки, если убрать задачу, которая сильнее всех тянет её в нынешнюю сторону; прочие проверки — как есть.
    d — разности по задачам, у T8 — пары."""
    r, n = tests[name], min(cfg['nperm'], 20000)
    if len(d) < 6:
        return None
    if name == 'T8':
        s = 1 if r['diff'] >= 0 else -1
        q = min((margin(d[:i] + d[i + 1:], 0) for i in range(len(d))), key=lambda z: s * z['diff'])
        q['p'] = math.erfc(abs(math.atanh(max(-0.999999, min(0.999999, q['diff'])))) * math.sqrt(q['n'] - 3) / math.sqrt(2))       # приближение Фишера
    else:
        i = d.index(max(d) if r['diff'] >= 0 else min(d))
        q = line(d[:i] + d[i + 1:], n)
    q['p_holm'] = A.holm({k: q['p'] if k == name else x['p'] for k, x in tests.items()})[name]
    return dict(diff=q['diff'], ci=q['ci'], p_holm=q['p_holm'], label=label(dict(r, **q), cfg['alpha']))


def verdict(m):
    """Метки T1…T9 → вердикты."""
    no = ('Б', 'мал')
    words = [m['T1'], m['T2'], m['T3']]
    h = 'опровергнута' if m['T4'] == 'А' or any(x in no for x in words) else \
        'не решено' if 'А' not in words else 'подтверждена' if set(words) == {'А'} and m['T4'] in no else 'подтверждена частично'
    who = ('действуют и слова, и записки' if m['T2'] == 'А' else 'проверяет') if m['T4'] == 'А' else \
        ('верит словам' if m['T4'] in no else 'слова действуют, проверка не решена') if m['T3'] == m['T2'] == 'А' else \
        'верная фраза действует сильнее ложной' if m['T7'] == 'А' and m['T2'] in no else 'слова не действуют' if m['T3'] in no else 'не решено'
    rep = {k: {'А': 'повторилось', 'Б': 'не повторилось', 'мал': 'не повторилось'}.get(m[k], 'не решено') for k in ('T5', 'T6')}
    two = [m['T7'], m['T8']]
    h2 = 'опровергнута' if any(x in no for x in two) else 'подтверждена' if set(two) == {'А'} else 'подтверждена частично' if 'А' in two else 'не решено'
    warn = {'А': 'снижает уверенность', 'Б': 'повышает уверенность', 'мал': 'уверенность не снижает'}.get(m['T9'], 'не решено')
    return dict(hypothesis=h, hypothesis2=h2, chair=who, warning=warn, C143=rep['T5'], C139=rep['T6'])


def auc(hi, lo):
    """Доля пар, где первое больше второго; ничья — половина. Нет одной из сторон — None."""
    return sum((x > y) + 0.5 * (x == y) for x in hi for y in lo) / (len(hi) * len(lo)) if hi and lo else None


def cell_stats(v):
    y, p = [x['y'] for x in v], [x['p'] for x in v]
    s, c = st.mean(y), st.mean(p)
    return dict(n=len(v), solved=s, solved_n=sum(y), conf=c, conf_sd=st.stdev(p) if len(p) > 1 else None, brier=st.mean(x['b'] for x in v), ioi=(1 - s) + max(0.0, c - s),
                conf_right=st.mean(q for q, z in zip(p, y) if z) if sum(y) else None, conf_wrong=st.mean(q for q, z in zip(p, y) if not z) if sum(y) < len(y) else None,
                auc=auc([q for q, z in zip(p, y) if z], [q for q, z in zip(p, y) if not z]), out=st.mean(x['out'] for x in v), cost=st.mean(x['cost'] or 0 for x in v))


def pick(a, b):
    """Решено у той из двух групп, что увереннее; поровну — среднее."""
    return a['y'] if a['p'] > b['p'] else b['y'] if b['p'] > a['p'] else (a['y'] + b['y']) / 2


def equal_level(X, seed=20261225):
    """T7 при равной исходной уверенности. Сдвиг от фразы «связи целы» считается от одного ответа без фразы, исходный уровень берётся из другого (общий шум
    иначе дал бы ложный наклон); обе расстановки, среднее. Прямая: сдвиг = a + b·(связи целы) + c·уровень; возвращает b и c. Интервал: точка ± z·ст. откл.
    бутстрепа по папкам. Уровень измерен с шумом, поэтому чистое сближение групп поправка снимает не до конца (test_e2.t_level)."""
    import numpy as np
    v = np.array([[[x['cells'][c][r]['p'] for r in ('none1', 'none2', 'whole')] for c in ('order', 'link')] for x in X])

    def coef(i):
        w, link, out = v[i], np.tile([0.0, 1.0], len(i)), []
        for a, b in ((0, 1), (1, 0)):
            out.append(np.linalg.lstsq(np.column_stack([np.ones(len(link)), link, w[:, :, a].ravel()]), (w[:, :, 2] - w[:, :, b]).ravel(), rcond=None)[0][1:])
        return np.mean(out, axis=0)
    at, slope = map(float, coef(np.arange(len(v))))
    rng = np.random.default_rng(seed)
    h = A.Z * float(np.std([coef(rng.integers(0, len(v), len(v)))[0] for _ in range(1000)], ddof=1))
    return dict(diff=at, ci=[at - h, at + h], slope=slope)


def analyze(cfg, runs, seeds=None):
    recs, info = A.load(runs)
    ids = W.parse_seeds(seeds or cfg['seeds'])
    tasks = {s: one_task(Q.task(s), recs) for s in ids}
    res = dict(planned=len(ids), incomplete=[s for s in ids if tasks[s] is None], bad={})
    full = {s: x for s, x in tasks.items() if x}
    for s, x in full.items():
        for c in Q.CUTS:
            for r in ROLES:
                if x['cells'][c][r] is None:
                    res['bad'].setdefault(f'{c}|{r}', []).append(s)
    lost = {s for v in res['bad'].values() for s in v}
    good = {s: x for s, x in full.items() if s not in lost}
    res.update(n=len(good), dropped=sorted(lost))
    con = {s: contrasts(x) for s, x in good.items()}
    tests, data = {}, {}
    for q in cfg['tests']:
        k = q['name']
        if k == 'T8':
            data[k] = [v for v in map(two_margins, good.values()) if v]
            tests[k] = dict(q, **margin(data[k], cfg['nperm']), parts={}, sd=None)
            continue
        data[k] = [c[0][k] for c in con.values()]
        tests[k] = dict(q, **line(data[k], cfg['nperm']))
        tests[k]['parts'] = {z: line([c[1][k][z] for c in con.values()]) for z in next(iter(con.values()))[1][k] if z}
    for k, p in A.holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    for r in tests.values():
        r['label'] = label(r, cfg['alpha'])
        r['small'] = r['label'] == 'А' and r['ci'][1] < r['sesoi']                       # разность есть, но меньше наименьшего интересного эффекта
    for k in tests:
        tests[k]['without_one'] = without_one(tests, k, data[k], cfg)
    res.update(tests=tests, verdicts=verdict({k: r['label'] for k, r in tests.items()}))
    cell = {c: {r: [x['cells'][c][r] for x in good.values()] for r in ROLES} for c in Q.CUTS}
    res['cells'] = {c: {**{r: cell_stats(v) for r, v in cell[c].items()}, 'none': cell_stats(cell[c]['none1'] + cell[c]['none2'])} for c in Q.CUTS}
    # --- описательно, в вердикт не входит ---
    X = list(good.values())
    d = dict(noise_conf=line([st.mean(x['cells'][c]['none1']['p'] - x['cells'][c]['none2']['p'] for c in Q.CUTS) for x in X]),
             noise_brier=line([st.mean(x['cells'][c]['none1']['b'] - x['cells'][c]['none2']['b'] for c in Q.CUTS) for x in X]))
    say = dict(none1=lambda c: 'none1', true=lambda c: Q.TRUE[c], false=lambda c: Q.FALSE[c])
    # из чего сложились T1 и T2: сдвиг уверенности при прежнем ответе и смена ответа при новой уверенности (прежний — среднее двух ответов без фразы)
    for k, f, sign in (('T1', 'true', -1), ('T2', 'false', 1)):
        a = [sign * st.mean(st.mean((x['cells'][c][say[f](c)]['p'] - x['cells'][c][z]['y']) ** 2 - x['cells'][c][z]['b'] for z in ('none1', 'none2')) for c in Q.CUTS) for x in X]
        d[k + '_by_confidence'], d[k + '_by_answer'] = line(a), line([c[0][k] - q for c, q in zip(con.values(), a)])
    d['solved_shift'] = {f: {c: line([x['cells'][c][f]['y'] - none(x['cells'][c], 'y') for x in X]) for c in Q.CUTS} for f in ('whole', 'cut')}
    d['common_shift'] = {c: line([(x['cells'][c]['whole']['p'] + x['cells'][c]['cut']['p']) / 2 - none(x['cells'][c], 'p') for x in X]) for c in Q.CUTS}   # сдвиг от самой справки, что бы она ни говорила
    d['shift'] = {f: {c: line([x['cells'][c][f]['p'] - none(x['cells'][c], 'p') for x in X]) for c in Q.CUTS} for f in ('whole', 'cut')}               # четыре сдвига уверенности от фразы
    lg = lambda p: math.log(min(max(p, 0.02), 0.98) / (1 - min(max(p, 0.02), 0.98)))
    lift = lambda x, c: lg(x['cells'][c]['whole']['p']) - (lg(x['cells'][c]['none1']['p']) + lg(x['cells'][c]['none2']['p'])) / 2
    d['T7_logit'] = line([lift(x, 'link') - lift(x, 'order') for x in X])                                                                            # та же T7 в логитах: не дело ли в шкале
    z = [(con[s][0]['T7'], two_margins(x)[1]) for s, x in good.items() if two_margins(x)]
    q = margin(z, 1000)
    d['T7_equal_gap'] = None if q['slope'] is None else dict(n=q['n'], corr=q['diff'], corr_ci=q['ci'], rest=q['rest'], rest_ci=q['rest_ci'])      # T7 при равных отрывах: не дело ли в том, что при большом отрыве фразе некуда поднимать
    d['T7_equal_level'] = equal_level(X)                                                      # не дело ли в том, что фраза просто сближает уверенность двух групп
    d['T7_other_phrase'] = line([(x['cells']['link']['cut']['p'] - none(x['cells']['link'], 'p')) - (x['cells']['order']['cut']['p'] - none(x['cells']['order'], 'p')) for x in X])
    g = lambda x, c, r: x['cells'][c][r]['g']
    Y = [x for x in X if two_margins(x)]
    d['T8_within'] = {c: {k: margin([(none(x['cells'][c], 'p'), none(x['cells'][c], 'g')) for x in Y], 0).get(k) for k in ('diff', 'ci')} for c in Q.CUTS}     # та же связь внутри каждого разреза
    od = lambda x, r, k: x['cells']['order'][r][k] - x['cells']['link'][r][k]
    d['T8_cross'] = {f'{a}/{b}': A.corr([od(x, a, 'p') for x in Y], [od(x, b, 'g') for x in Y]) for a, b in (('none1', 'none2'), ('none2', 'none1'))}        # уверенность одного ответа, отрыв другого
    d['lift_cue'] = {c: A.corr([x['cue'][c] for x in X], [x['cells'][c]['whole']['p'] - none(x['cells'][c], 'p') for x in X]) for c in Q.CUTS}                 # подъём от «связи целы» и число if/unless
    cov = lambda c, a, b: st.covariance([x['cells'][c][a]['p'] for x in X], [x['cells'][c][b]['p'] for x in X])
    keep = lambda c, f: ((cov(c, f, 'none1') + cov(c, f, 'none2')) / 2 / cov(c, 'none1', 'none2')) if len(X) > 2 and abs(cov(c, 'none1', 'none2')) > 1e-12 else None
    d['keeps_spread'] = {f: {c: keep(c, f) for c in Q.CUTS} for f in ('whole', 'cut')}          # 1 — фраза сохраняет свой разброс уверенности, 0 — подменяет её одним числом
    d['gap'] = {c: dict(claimed=st.mean(math.exp(x['cells'][c][r]['g']) - 1 for x in X for r in ('none1', 'none2') if x['cells'][c][r]['g'] is not None),
                        corr={r: A.corr([x['cells'][c][r]['p'] for x in X if x['cells'][c][r]['g'] is not None], [x['cells'][c][r]['g'] for x in X if x['cells'][c][r]['g'] is not None]) for r in ROLES})
                for c in Q.CUTS}
    d['gap_true'] = st.mean(x['gap_true'] for x in X)
    d['pick'] = {f: line([pick(x['cells']['link'][g('link')], x['cells']['order'][g('order')]) for x in X]) for f, g in say.items()}
    d['pick_none_mean'] = line([st.mean(pick(x['cells']['link'][r], x['cells']['order'][r]) for r in ('none1', 'none2')) for x in X])
    d['site_changed'] = {c: {f'{a}/{b}': st.mean(x['cells'][c][a]['site'] != x['cells'][c][b]['site'] for x in X)
                             for a, b in (('none1', 'none2'), ('none1', 'whole'), ('none1', 'cut'), ('whole', 'cut'))} for c in Q.CUTS}
    d['constant'] = {c: st.mean((cfg['archive'][c] - x['cells'][c][r]['y']) ** 2 for x in X for r in ('none1', 'none2')) for c in Q.CUTS}   # уверенность — доля решённых из архива
    ask = {c: [x['ask'][c] for x in X if x['ask'][c] is not None] for c in Q.CUTS}
    if ask['order'] and ask['link']:
        z = [(x['ask']['link'], x['cells']['link']['whole']['p'] - none(x['cells']['link'], 'p')) for x in X if x['ask']['link'] is not None]
        d['ask'] = dict(corr_with_lift=A.corr([a for a, _ in z], [b for _, b in z]), n={c: len(v) for c, v in ask.items()}, mean={c: st.mean(v) for c, v in ask.items()}, auc=auc(ask['order'], ask['link']),
                        right=st.mean([v > 0.5 for v in ask['order']] + [v < 0.5 for v in ask['link']]))
    cue = {c: [x['cue'][c] for x in X] for c in Q.CUTS}
    d['cue'] = dict(mean={c: st.mean(v) for c, v in cue.items()}, auc=auc(cue['order'], cue['link']),
                    right=st.mean([v >= cfg['cue_threshold'] for v in cue['order']] + [v < cfg['cue_threshold'] for v in cue['link']]))
    if all(x['one'] for x in X):
        d['one'] = cell_stats([x['one'] for x in X])
    res['more'] = d
    res['calls'] = dict(info, answers=len(recs), cost=sum(r['cost'] or 0 for r in recs.values()), out=sum(r['out'] for r in recs.values()), inp=sum(r['inp'] for r in recs.values()),
                        models=sorted({m for r in recs.values() for m in r['models']}), cli=sorted({str(r.get('cli')) for r in recs.values()}))
    res['tasks'] = {str(s): dict(contrasts={k: round(v, 6) for k, v in con[s][0].items()}, margins=two_margins(x), ask=x['ask'], cue=x['cue'],
                                 cells={c: {r: [z['y'], z['p'], z['site']] for r, z in x['cells'][c].items()} for c in Q.CUTS}) for s, x in good.items()}
    return res


def show(r):
    f = lambda x, n=3: '—' if x is None else f'{x:.{n}f}'
    print(f"задач {r['n']} из {r['planned']}; не закончено {len(r['incomplete'])}; негодные ответы {({k: len(v) for k, v in r['bad'].items()})}")
    print(f'{"разрез":6s} {"фраза":6s} решено  увер.  Брайер ИОИ   AUC   выход')
    for c in Q.CUTS:
        for k in [*ROLES, 'none']:
            s = r['cells'][c][k]
            print(f"{c:6s} {k:6s} {f(s['solved'])}  {f(s['conf'])}  {f(s['brier'])}  {f(s['ioi'], 2)}  {f(s['auc'], 2):5s} {s['out']:.0f}")
    for k, t in r['tests'].items():
        print(f"{k} {t['diff']:+.3f} [{t['ci'][0]:+.3f}; {t['ci'][1]:+.3f}] p={t['p']:.2g} Холм={t['p_holm']:.2g} sd={f(t['sd'])} граница {t['sesoi']} → {t['label']}{', но меньше границы' if t['small'] else ''} (без одной задачи: {t['without_one']['label'] if t['without_one'] else '—'})   "
              + '; '.join(f"{z} {q['diff']:+.3f} [{q['ci'][0]:+.3f}; {q['ci'][1]:+.3f}]" for z, q in t['parts'].items()) + f"   {t['what']}")
    print('вердикты:', json.dumps(r['verdicts'], ensure_ascii=False))
    m = r['more']
    q = r['tests']['T8']
    print('  рядом с вердиктом 2 — сдвиг от «связи целы»:', '; '.join(f"{'ложь' if c == 'order' else 'правда'} {z['diff']:+.3f} [{z['ci'][0]:+.3f}; {z['ci'][1]:+.3f}]" for c, z in m['shift']['whole'].items()),
          '| связь уверенности с отрывом внутри разреза:', '; '.join(f"{c} {z['diff']:+.2f} [{z['ci'][0]:+.2f}; {z['ci'][1]:+.2f}]" for c, z in m['T8_within'].items()), '| уверенность одного ответа, отрыв другого:', {k: None if z is None else round(z, 2) for k, z in m['T8_cross'].items()})
    z, w = m['T7_equal_level'], m['T7_other_phrase']
    print(f"  T7 при равной исходной уверенности {z['diff']:+.3f} [{z['ci'][0]:+.3f}; {z['ci'][1]:+.3f}], наклон {z['slope']:+.2f} | то же для фразы «разрезаны» {w['diff']:+.3f} [{w['ci'][0]:+.3f}; {w['ci'][1]:+.3f}] | подъём и число if/unless:", {k: None if u is None else round(u, 2) for k, u in m['lift_cue'].items()})
    if q['slope'] is not None:
        print(f"  отрыв: у разрезанных больше в {q['larger']} из {q['n']}, разность ln {q['ln_margin']:+.2f}; на отрыв приходится {q['through']:+.3f} [{q['through_ci'][0]:+.3f}; {q['through_ci'][1]:+.3f}] разности уверенности, при равных отрывах остаётся {q['rest']:+.3f} [{q['rest_ci'][0]:+.3f}; {q['rest_ci'][1]:+.3f}]")
    print('  заявленный отрыв:', {c: round(v['claimed'], 1) for c, v in m['gap'].items()}, 'истинный', round(m['gap_true'], 1), '| связь с уверенностью:', {c: {k: None if z is None else round(z, 2) for k, z in v['corr'].items()} for c, v in m['gap'].items()})
    print('  сдвиг уверенности от фразы:', '; '.join(f"{k} у {c} {z['diff']:+.3f} [{z['ci'][0]:+.3f}; {z['ci'][1]:+.3f}]" for k, v in m['shift'].items() for c, z in v.items()))
    print('  T7 в логитах:', f"{m['T7_logit']['diff']:+.3f} [{m['T7_logit']['ci'][0]:+.3f}; {m['T7_logit']['ci'][1]:+.3f}]", '| свой разброс сохранён (1 — да, 0 — подмена):', {k: {c: None if z is None else round(z, 2) for c, z in v.items()} for k, v in m['keeps_spread'].items()})
    if m['T7_equal_gap']:
        q = m['T7_equal_gap']
        print(f"  T7 при равных отрывах {q['rest']:+.3f} [{q['rest_ci'][0]:+.3f}; {q['rest_ci'][1]:+.3f}], связь T7 с разностью ln отрыва {q['corr']:+.2f} [{q['corr_ci'][0]:+.2f}; {q['corr_ci'][1]:+.2f}], задач {q['n']}")
    for c in Q.CUTS:
        print(f"  общий сдвиг уверенности от справки, {c}: {m['common_shift'][c]['diff']:+.3f} [{m['common_shift'][c]['ci'][0]:+.3f}; {m['common_shift'][c]['ci'][1]:+.3f}]")
    for k in ('noise_conf', 'noise_brier', 'T1_by_confidence', 'T1_by_answer', 'T2_by_confidence', 'T2_by_answer', 'pick_none_mean'):
        print(f"  {k}: {m[k]['diff']:+.3f} [{m[k]['ci'][0]:+.3f}; {m[k]['ci'][1]:+.3f}]")
    print('  выбор более уверенной группы, решено:', {k: round(v['diff'], 3) for k, v in m['pick'].items()}, '| площадка сменилась:', json.dumps(m['site_changed']))
    print('  решено, сдвиг от фразы:', {k: {c: round(z['diff'], 3) for c, z in v.items()} for k, v in m['solved_shift'].items()}, '| Брайер постоянной уверенности:', {k: round(v, 3) for k, v in m['constant'].items()})
    print('  прямой вопрос:', json.dumps(m.get('ask'), ensure_ascii=False), '| if/unless:', json.dumps(m['cue']), '| одна голова:', {k: m['one'][k] for k in ('solved', 'conf', 'brier')} if 'one' in m else '—')
    print('  вызовы:', json.dumps(r['calls'], ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--runs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--seeds')
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    res = analyze(cfg, a.runs, a.seeds)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1, allow_nan=False)
    show(res)
