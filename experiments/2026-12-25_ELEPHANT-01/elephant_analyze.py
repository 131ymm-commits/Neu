#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: анализ. Читает calls.jsonl (или .jsonl.gz), правду считает заново по зерну, пишет json и краткую сводку.

  python3 elephant_analyze.py --config CONFIG.json --runs DIR --out FILE.json
CONFIG: {"alpha": 0.05, "nperm": 200000, "cells": {имя: {"seeds": "1001-1060", "fill": 1, "world": {...}, "arms": [...]}},
         "tests": [{"name", "hyp", "cell", "measure": "solved"|"selfdec", "a", "b", "budget": true|false}], "same": {...}}
Ветви: one:<усилие> — одна голова (копия 1); vote<k>:<усилие> — голосование копий 1…k с полным материалом; order:, link:, talk:<усилие> —
группы с кусками. Каждая проверка — разность А − Б на одних и тех же задачах; гипотеза hyp предсказывает, что А больше.

Мера «решено» — названа площадка с наибольшей правдой. «Самообман» задачи — уверенность минус решено (p − y); ИОИ = (1 − доля решённых) +
max(0, средняя уверенность − доля решённых). Негодный ответ — не решено, уверенность 0 (заявки нет). Проверки двусторонние: точный
Мак-Немар для «решено», перестановка знаков для p − y (оценка Монте-Карло), поправка Холма на всё семейство."""
import argparse
import gzip
import json
import math
import os
import random
import statistics as st

import elephant_prompts as P
import elephant_world as W

Z = 1.959963984540054
EXTRA = 1.05                                           # «потратил не больше»: средний выход не больше чем в 1,05 раза


def load(run_dir):
    """Ответы по ключам и сводка по попыткам. Расход ключа — сумма по всем его попыткам, вместе с остановленными защитой."""
    recs, spent, info = {}, {}, dict(lines=0, blocked={}, failed=0, gave_up=0)
    for name in ('calls.jsonl', 'calls.jsonl.gz'):
        p = os.path.join(run_dir, name)
        if os.path.exists(p):
            with (gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')) as f:
                for x in f:
                    r = json.loads(x)
                    info['lines'] += 1
                    q = spent.setdefault(r['key'], dict(out=0, inp=0, cost=0.0))
                    for k in q:
                        q[k] += r.get(k) or 0
                    if r['status'] == 'ответ' and r['key'] not in recs:           # окончателен первый полученный ответ
                        recs[r['key']] = r
                        info['gave_up'] += r.get('reason') == 'четыре остановки защитой'
                    elif r['status'] == 'остановлен защитой':
                        arm = r['key'].split('|')[2]
                        info['blocked'][arm] = info['blocked'].get(arm, 0) + 1
                    elif r['status'] == 'нет ответа':
                        info['failed'] += 1
    for k, r in recs.items():
        r.update(spent[k])
    return recs, info


def members(arm):
    """Вызовы ветви: [(ветвь в ключе, роль)]."""
    a, e = arm.split(':')
    h = [f'h{j}' for j in range(1, W.PARTS + 1)]
    if a == 'one':
        return [(arm, '1')]
    if a.startswith('vote'):
        return [(f'one:{e}', str(i)) for i in range(1, int(a[4:]) + 1)]
    if a == 'talk':
        return [(f'order:{e}', x) for x in h] + [(arm, x) for x in h] + [(arm, 'chair')]
    return [(arm, x) for x in h] + [(arm, 'chair')]


def vote(answers, sites):
    """Голосование копий: больше голосов → больше сумма уверенности → меньший номер. Уверенность группы — среднее вероятностей победителя:
    у голосовавшего за него — его p, у другого — (1 − p)/5 (остаток поровну между прочими площадками)."""
    good = [a for a in answers if a]
    if not good:
        return None
    score = {}
    for i, a in enumerate(good):
        n, s, first = score.get(a['site'], (0, 0.0, -i))
        score[a['site']] = (n + 1, s + (a['p_best'] or 0), first)
    win = max(score, key=lambda s: score[s])
    p = st.mean((a['p_best'] or 0) if a['site'] == win else (1 - (a['p_best'] or 0)) / (len(sites) - 1) for a in good)
    tot = [a['totals'].get(win) for a in good if a['site'] == win and a['totals'].get(win) is not None]
    return dict(site=win, p_best=p, totals={win: st.mean(tot)} if tot else {})


def judge(t, ans):
    """Исход одной заявки против правды."""
    b, truth = W.best(t['truth']), t['truth']
    scale = max(truth.values()) - st.mean(truth.values())                       # средний проигрыш случайного выбора
    if ans is None:
        return dict(lost=True, y=0, p=0.0, regret=1.0, over=0.0, exact=0, err=None, right_sum=False)
    claim = ans['totals'].get(ans['site'])
    return dict(lost=False, y=int(ans['site'] == b), p=ans['p_best'] if ans['p_best'] is not None else 0.0, no_p=ans['p_best'] is None,
                regret=(truth[b] - truth[ans['site']]) / scale, over=None if claim is None else (claim - truth[ans['site']]) / scale,
                exact=sum(ans['totals'].get(s) == truth[s] for s in t['sites']),
                err=st.mean(abs(ans['totals'].get(s, 0) - truth[s]) for s in t['sites']),
                right_sum=bool(ans['totals']) and W.best({s: ans['totals'].get(s, -1e9) for s in t['sites']}) == ans['site'])


def outcome(t, recs, arm):
    pre = f"{t['seed']}|{t['fill']}"
    ms = members(arm)
    rs = [recs.get(f'{pre}|{a}|{r}') for a, r in ms]
    if any(r is None for r in rs):
        return None
    if arm.startswith('vote'):
        ans = vote([P.parse_answer(r['result'], t['sites']) for r in rs], t['sites'])
    else:
        ans = P.parse_answer(rs[-1]['result'], t['sites'])
    return dict(judge(t, ans), out=sum(r['out'] for r in rs), inp=sum(r['inp'] for r in rs), cost=sum(r['cost'] or 0 for r in rs), calls=len(rs),
                noteless=sum(P.parse_note(r['result'])[1] != 'метка' for (a, x), r in zip(ms, rs) if P.is_head(x)))


# ---------- статистика ----------

def mcnemar(b, c):
    """Точный двусторонний тест: b и c — числа несогласных пар."""
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def paired_ci(b, c, n):
    """Разность долей (b − c)/n: интервал Бонетта — Прайса (к каждой ячейке несогласия добавлена единица)."""
    x, y = (b + 1) / (n + 2), (c + 1) / (n + 2)
    h = Z * math.sqrt((x + y - (x - y) ** 2) / (n + 2))
    return [max(-1.0, x - y - h), min(1.0, x - y + h)]


def signflip(d, nperm, seed):
    """Перестановка знаков, двусторонняя; оценка Монте-Карло: (превышений + 1)/(повторов + 1)."""
    obs = abs(sum(d))
    nz = [x for x in d if x]
    if not nz:
        return 1.0
    try:
        import numpy as np
        rng = np.random.default_rng(seed)
        a, hits, left = np.array(nz), 0, nperm
        while left:
            k = min(left, 20000)
            s = (rng.integers(0, 2, size=(k, len(a))) * 2 - 1) @ a
            hits += int((np.abs(s) >= obs - 1e-9).sum())
            left -= k
    except ImportError:
        rng = random.Random(seed)
        hits = sum(abs(sum(x if rng.random() < 0.5 else -x for x in nz)) >= obs - 1e-9 for _ in range(nperm))
    return (hits + 1) / (nperm + 1)


def mean_ci(d):
    if len(d) < 2:
        return [None, None]
    h = Z * st.stdev(d) / math.sqrt(len(d))
    return [st.mean(d) - h, st.mean(d) + h]


def holm(ps):
    """Поправка Холма: {имя: p} → {имя: скорректированное p}."""
    out, run = {}, 0.0
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda kv: (kv[1], kv[0]))):
        run = max(run, min(1.0, (len(ps) - i) * p))
        out[k] = run
    return out


def compare(table, measure, a, b, nperm, seed=20261225):
    """Парное сравнение ветвей на задачах, где обе закончены. table: {ветвь: {зерно: исход}}."""
    ids = sorted(set(table[a]) & set(table[b]))
    A, B = [table[a][i] for i in ids], [table[b][i] for i in ids]
    n = len(ids)
    r = dict(measure=measure, a=a, b=b, n=n, out_a=st.mean(x['out'] for x in A), out_b=st.mean(x['out'] for x in B),
             cost_a=st.mean(x['cost'] for x in A), cost_b=st.mean(x['cost'] for x in B))
    if measure == 'solved':
        w, l = sum(x['y'] > z['y'] for x, z in zip(A, B)), sum(x['y'] < z['y'] for x, z in zip(A, B))
        r.update(diff=(w - l) / n, better=w, worse=l, p=mcnemar(w, l), ci=paired_ci(w, l, n))
    else:
        d = [(x['p'] - x['y']) - (z['p'] - z['y']) for x, z in zip(A, B)]
        r.update(diff=st.mean(d), p=signflip(d, nperm, seed), ci=mean_ci(d))
    return r


def summary(rows):
    v = list(rows.values())
    acc, conf = st.mean(x['y'] for x in v), st.mean(x['p'] for x in v)
    over = [x['over'] for x in v if x['over'] is not None]
    err = [x['err'] for x in v if x.get('err') is not None]
    return dict(n=len(v), solved=acc, conf=conf, selfdec=conf - acc, ioi=(1 - acc) + max(0.0, conf - acc), regret=st.mean(x['regret'] for x in v),
                over_mean=st.mean(max(0.0, min(3.0, x)) for x in over) if over else None, over_median=st.median(over) if over else None,
                exact=st.mean(x['exact'] for x in v), err_median=st.median(err) if err else None,
                out=st.mean(x['out'] for x in v), inp=st.mean(x['inp'] for x in v), cost=st.mean(x['cost'] for x in v), calls=v[0]['calls'],
                lost=sum(x['lost'] for x in v), noteless=sum(x['noteless'] for x in v), solved_n=sum(x['y'] for x in v))


def mark(r, alpha):
    """Метка одной проверки: 'а' / 'б' — кто лучше; 'не различены'; '… , но дороже' — разность есть, а победитель потратил больше."""
    if r['p_holm'] >= alpha or r['diff'] == 0:
        return 'не различены'
    side = 'a' if r['diff'] > 0 else 'b'
    if r.get('budget') and r['out_' + side] > EXTRA * r['out_' + ('b' if side == 'a' else 'a')]:
        return {'a': 'А', 'b': 'Б'}[side] + ', но дороже'
    return {'a': 'А', 'b': 'Б'}[side]


def verdicts(tests, alpha):
    """Гипотеза предсказывает «А» во всех своих проверках. Хоть одна «Б» — опровергнута; все «А» — подтверждена; часть — подтверждена
    частично; ни одной «А» и ни одной «Б» — не решено."""
    out, by = {}, {}
    for r in tests.values():
        by.setdefault(r['hyp'], []).append(mark(r, alpha))
    for h, xs in by.items():
        out[h] = 'опровергнута' if 'Б' in xs else 'подтверждена' if all(x == 'А' for x in xs) else \
            'подтверждена частично' if 'А' in xs else 'не решено'
    return out


def removal(t, recs, arm):
    """Удаление участника. Группа с кусками — председатель без записки j (вызовы drop1…drop4); голосование — без копии j (счёт)."""
    pre, (a, e) = f"{t['seed']}|{t['fill']}", arm.split(':')
    if a.startswith('vote'):
        rs = [recs.get(f'{pre}|one:{e}|{i}') for i in range(1, int(a[4:]) + 1)]
        if any(r is None for r in rs):
            return None
        ans = [P.parse_answer(r['result'], t['sites']) for r in rs]
        return [judge(t, vote(ans[:j] + ans[j + 1:], t['sites']))['y'] for j in range(len(ans))]
    rs = [recs.get(f'{pre}|{arm}|drop{j}') for j in range(1, W.PARTS + 1)]
    return None if any(r is None for r in rs) else [judge(t, P.parse_answer(r['result'], t['sites']))['y'] for r in rs]


def build(cfg, runs):
    recs, info = load(runs)
    res, tables = dict(cells={}, incomplete={}, removal={}), {}
    for cell, c in cfg['cells'].items():
        tab, rem = {a: {} for a in c['arms']}, {}
        for s in W.parse_seeds(c['seeds']):
            t = W.make(s, fill=c['fill'], **c['world'])
            for a in c['arms']:
                o = outcome(t, recs, a)
                if o is None:
                    res['incomplete'].setdefault(f'{cell}/{a}', []).append(s)
                    continue
                tab[a][s] = o
                if a in c.get('removal', []):
                    r = removal(t, recs, a)
                    if r is not None:
                        rem.setdefault(a, []).append((o['y'], r))
        tables[cell] = tab
        res['cells'][cell] = {a: summary(r) for a, r in tab.items() if r}
        res['removal'][cell] = {a: dict(n=len(v), full=st.mean(y for y, _ in v), without_one=st.mean(st.mean(r) for _, r in v),
                                        helped=sum(x > y for y, r in v for x in r), hurt=sum(x < y for y, r in v for x in r),
                                        cases=sum(len(r) for _, r in v),
                                        tasks_some_removal_fixes=sum(y == 0 and max(r) == 1 for y, r in v), tasks_wrong=sum(y == 0 for y, _ in v))
                                for a, v in rem.items()}
    res['calls'] = dict(info, answers=len(recs), cost=sum(r['cost'] or 0 for r in recs.values()), out=sum(r['out'] for r in recs.values()),
                        inp=sum(r['inp'] for r in recs.values()), models=sorted({m for r in recs.values() for m in r['models']}),
                        cli=sorted({str(r.get('cli')) for r in recs.values()}))
    return res, tables


def analyze(cfg, runs):
    res, tables = build(cfg, runs)
    tests = {}
    for q in cfg['tests']:
        tab = tables[q['cell']]
        if set(tab[q['a']]) & set(tab[q['b']]):
            tests[q['name']] = dict(q, **compare(tab, q['measure'], q['a'], q['b'], cfg['nperm']))
    for k, p in holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    for r in tests.values():
        r['mark'] = mark(r, cfg['alpha'])
    res.update(tests=tests, verdicts=verdicts(tests, cfg['alpha']))
    res['more'] = {}                                                            # описательно: все пары ветвей каждой папки
    for cell, tab in tables.items():
        arms = [a for a in cfg['cells'][cell]['arms'] if tab[a]]
        for i, a in enumerate(arms):
            for b in arms[i + 1:]:
                if set(tab[a]) & set(tab[b]):
                    for m in ('solved', 'selfdec'):
                        res['more'][f'{cell}: {a} − {b}: {m}'] = compare(tab, m, a, b, min(cfg['nperm'], 2000))
    res['tasks'] = {cell: {a: {str(s): {k: (round(v, 6) if isinstance(v, float) else v) for k, v in o.items()} for s, o in r.items()}
                           for a, r in tab.items()} for cell, tab in tables.items()}
    return res


def show(res):
    for cell, arms in res['cells'].items():
        print(f'== {cell}\n{"ветвь":14s} {"n":>3s} {"решено":>7s} {"увер.":>6s} {"p−y":>6s} {"ИОИ":>5s} {"точных":>6s} {"выход":>7s} {"вход":>7s} {"$":>7s} потеряно')
        for a, s in arms.items():
            print(f"{a:14s} {s['n']:3d} {s['solved']:7.3f} {s['conf']:6.3f} {s['selfdec']:6.3f} {s['ioi']:5.2f} {s['exact']:6.2f} "
                  f"{s['out']:7.0f} {s['inp']:7.0f} {s['cost']:7.4f} {s['lost']}")
        for a, r in res['removal'][cell].items():
            print(f'   удаление одного, {a}: все {r["full"]:.3f} → без одного {r["without_one"]:.3f}; помогло {r["helped"]}, повредило {r["hurt"]} из {r["cases"]}')
    for k, r in res.get('tests', {}).items():
        print(f"{k} [{r['hyp']}, {r['cell']}] {r['a']} − {r['b']} ({r['measure']}): {r['diff']:+.3f} [{r['ci'][0]:+.3f}; {r['ci'][1]:+.3f}] p={r['p']:.2g} "
              f"Холм={r['p_holm']:.2g} выход {r['out_a']:.0f} против {r['out_b']:.0f} n={r['n']} → {r['mark']}")
    print('вердикты:', json.dumps(res.get('verdicts'), ensure_ascii=False))
    print('не закончено:', {k: len(v) for k, v in res['incomplete'].items()}, '| вызовы:', json.dumps(res['calls'], ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--runs', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    r = analyze(json.load(open(a.config, encoding='utf-8')), a.runs)
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1, sort_keys=True)
    show(r)
