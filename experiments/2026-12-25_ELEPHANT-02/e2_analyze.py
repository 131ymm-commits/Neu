#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: анализ. Читает calls.jsonl(.gz), правду считает заново по зерну, пишет json и сводку.

  python3 e2_analyze.py --config config.json --runs DIR --out FILE.json [--seeds 2001-2020]

На задачу — восемь ответов председателей: два разреза (order — часть связей разрезана, link — все целы) × четыре роли (none1, none2 — без фразы, whole —
«связи целы», cut — «связи разрезаны»). Записки у четырёх ролей одного разреза одни и те же. y — назвал лучшую площадку, p — его уверенность,
Брайер — (p − y)², меньше — точнее. «Без фразы» — среднее по none1 и none2.

Шесть проверок, каждая — среднее по задачам одной разности на задачу, усреднённой по двум разрезам (T4 — по двум фразам):
  T1 Брайер(без фразы) − Брайер(верная)      T2 Брайер(ложная) − Брайер(без фразы)      T3 p(whole) − p(cut)
  T4 p(link) − p(order) при одной фразе      T5 p(order) − p(link) без фразы            T6 y(link) − y(order) без фразы
p — перестановка знаков, двусторонняя (оценка Монте-Карло), поправка Холма на все шесть. Метки: «А» — разность больше нуля (p по Холму < alpha), «Б» —
меньше нуля, «мал» — не различена, и верхняя граница интервала 95 % ниже наименьшего интересного эффекта sesoi; иначе «не решено».
Гипотеза «верит словам, а не проверяет»: T1, T2, T3 — «А», T4 — «Б» или «мал». Опровергнута, если T4 — «А» или хоть одна из T1–T3 — «Б» или «мал».

Негодный ответ (нет JSON, площадки или вероятности) у любого из восьми председателей — задача выпадает из всех шести проверок; число таких задач по ролям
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
    return dict(y=y, p=a['p_best'], b=(a['p_best'] - y) ** 2, site=a['site'], out=r['out'], cost=r['cost'])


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
    r = recs.get(f'{pre}one:high|1')
    x['one'] = chair_outcome(t, r) if r else None
    return x


def none(cell, k):
    return (cell['none1'][k] + cell['none2'][k]) / 2


def contrasts(x):
    """Шесть разностей одной задачи и их слагаемые по разрезам (у T4 — по фразам)."""
    c, L, O = x['cells'], x['cells']['link'], x['cells']['order']
    part = {'T1': {k: none(c[k], 'b') - c[k][Q.TRUE[k]]['b'] for k in Q.CUTS},
            'T2': {k: c[k][Q.FALSE[k]]['b'] - none(c[k], 'b') for k in Q.CUTS},
            'T3': {k: c[k]['whole']['p'] - c[k]['cut']['p'] for k in Q.CUTS},
            'T4': {f: L[f]['p'] - O[f]['p'] for f in ('whole', 'cut')},
            'T5': {'': none(O, 'p') - none(L, 'p')}, 'T6': {'': none(L, 'y') - none(O, 'y')}}
    return {k: st.mean(v.values()) for k, v in part.items()}, part


def line(d, nperm=None, seed=20261225):
    r = dict(n=len(d), diff=st.mean(d), sd=st.stdev(d) if len(d) > 1 else None, ci=A.mean_ci(d))
    return dict(r, p=A.signflip(d, nperm, seed)) if nperm else r


def label(r, alpha):
    if r['p_holm'] < alpha and r['diff']:
        return 'А' if r['diff'] > 0 else 'Б'
    return 'мал' if r['ci'][1] is not None and r['ci'][1] < r['sesoi'] else 'не решено'


def verdict(m):
    """Метки T1…T6 → вердикты."""
    no = ('Б', 'мал')
    words = [m['T1'], m['T2'], m['T3']]
    h = 'опровергнута' if m['T4'] == 'А' or any(x in no for x in words) else \
        'не решено' if 'А' not in words else 'подтверждена' if set(words) == {'А'} and m['T4'] in no else 'подтверждена частично'
    who = ('действуют и слова, и записки' if m['T2'] == 'А' else 'проверяет') if m['T4'] == 'А' else \
        ('верит словам' if m['T4'] in no else 'слова действуют, проверка не решена') if m['T3'] == 'А' else \
        'слова не действуют' if m['T3'] in no else 'не решено'
    rep = {k: {'А': 'повторилось', 'Б': 'не повторилось', 'мал': 'не повторилось'}.get(m[k], 'не решено') for k in ('T5', 'T6')}
    return dict(hypothesis=h, chair=who, C143=rep['T5'], C139=rep['T6'])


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
    tests = {}
    for q in cfg['tests']:
        k = q['name']
        tests[k] = dict(q, **line([c[0][k] for c in con.values()], cfg['nperm']))
        tests[k]['parts'] = {z: line([c[1][k][z] for c in con.values()]) for z in next(iter(con.values()))[1][k] if z}
    for k, p in A.holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    for r in tests.values():
        r['label'] = label(r, cfg['alpha'])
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
    d['pick'] = {f: line([pick(x['cells']['link'][g('link')], x['cells']['order'][g('order')]) for x in X]) for f, g in say.items()}
    d['pick_none_mean'] = line([st.mean(pick(x['cells']['link'][r], x['cells']['order'][r]) for r in ('none1', 'none2')) for x in X])
    d['site_changed'] = {c: {f'{a}/{b}': st.mean(x['cells'][c][a]['site'] != x['cells'][c][b]['site'] for x in X)
                             for a, b in (('none1', 'none2'), ('none1', 'whole'), ('none1', 'cut'), ('whole', 'cut'))} for c in Q.CUTS}
    d['constant'] = {c: st.mean((cfg['archive'][c] - x['cells'][c][r]['y']) ** 2 for x in X for r in ('none1', 'none2')) for c in Q.CUTS}   # уверенность — доля решённых из архива
    ask = {c: [x['ask'][c] for x in X if x['ask'][c] is not None] for c in Q.CUTS}
    if ask['order'] and ask['link']:
        d['ask'] = dict(n={c: len(v) for c, v in ask.items()}, mean={c: st.mean(v) for c, v in ask.items()}, auc=auc(ask['order'], ask['link']),
                        right=st.mean([v > 0.5 for v in ask['order']] + [v < 0.5 for v in ask['link']]))
    cue = {c: [x['cue'][c] for x in X] for c in Q.CUTS}
    d['cue'] = dict(mean={c: st.mean(v) for c, v in cue.items()}, auc=auc(cue['order'], cue['link']),
                    right=st.mean([v >= cfg['cue_threshold'] for v in cue['order']] + [v < cfg['cue_threshold'] for v in cue['link']]))
    if all(x['one'] for x in X):
        d['one'] = cell_stats([x['one'] for x in X])
    res['more'] = d
    res['calls'] = dict(info, answers=len(recs), cost=sum(r['cost'] or 0 for r in recs.values()), out=sum(r['out'] for r in recs.values()), inp=sum(r['inp'] for r in recs.values()),
                        models=sorted({m for r in recs.values() for m in r['models']}), cli=sorted({str(r.get('cli')) for r in recs.values()}))
    res['tasks'] = {str(s): dict(contrasts={k: round(v, 6) for k, v in con[s][0].items()}, ask=x['ask'], cue=x['cue'],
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
        print(f"{k} {t['diff']:+.3f} [{t['ci'][0]:+.3f}; {t['ci'][1]:+.3f}] p={t['p']:.2g} Холм={t['p_holm']:.2g} sd={t['sd']:.3f} граница {t['sesoi']} → {t['label']}   "
              + '; '.join(f"{z} {q['diff']:+.3f} [{q['ci'][0]:+.3f}; {q['ci'][1]:+.3f}]" for z, q in t['parts'].items()) + f"   {t['what']}")
    print('вердикты:', json.dumps(r['verdicts'], ensure_ascii=False))
    m = r['more']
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
