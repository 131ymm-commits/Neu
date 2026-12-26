#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: пересчёт итогов другим кодом. Из опыта берутся тексты поручений (e2_prompts) и генератор задач; чтение журнала, разбор ответов и правда —
из пересчёта ELEPHANT-01 (recheck.py: свой разбор регулярными выражениями, правда — из текста записок). Проверки записаны здесь одной таблицей весов
по восьми клеткам, а p считается не перестановками наугад, а точно: распределение суммы ±|d| — свёрткой на сетке 1e-5. Только у T8 (связь уверенности с
заявленным отрывом) p — своя перестановка с другим потоком случайных чисел.

  python3 e2_recheck.py --config config.json --runs DIR --analysis FILE.json [--seeds …]      — код 0, если расхождений нет

Сохранность: sha256 каждого поручения из журнала равен sha256 поручения, собранного заново из зерна и записанных записок."""
import argparse
import hashlib
import json
import math
import re
import sys

import numpy as np

import e2_prompts as Q
from e2_prompts import P, W
import recheck as R1

bad = []
HALF, QUART = 0.5, 0.25
#      величина, {(разрез, роль): вес}
WEIGHTS = {
    'T1': ('b', {('link', 'none1'): QUART, ('link', 'none2'): QUART, ('order', 'none1'): QUART, ('order', 'none2'): QUART, ('link', 'whole'): -HALF, ('order', 'cut'): -HALF}),
    'T2': ('b', {('link', 'none1'): -QUART, ('link', 'none2'): -QUART, ('order', 'none1'): -QUART, ('order', 'none2'): -QUART, ('link', 'cut'): HALF, ('order', 'whole'): HALF}),
    'T3': ('p', {('link', 'whole'): HALF, ('order', 'whole'): HALF, ('link', 'cut'): -HALF, ('order', 'cut'): -HALF}),
    'T4': ('p', {('link', 'whole'): HALF, ('link', 'cut'): HALF, ('order', 'whole'): -HALF, ('order', 'cut'): -HALF}),
    'T5': ('p', {('order', 'none1'): HALF, ('order', 'none2'): HALF, ('link', 'none1'): -HALF, ('link', 'none2'): -HALF}),
    'T6': ('y', {('link', 'none1'): HALF, ('link', 'none2'): HALF, ('order', 'none1'): -HALF, ('order', 'none2'): -HALF}),
    'T7': ('p', {('link', 'whole'): 1, ('link', 'none1'): -HALF, ('link', 'none2'): -HALF, ('order', 'whole'): -1, ('order', 'none1'): HALF, ('order', 'none2'): HALF}),
    'T9': ('p', {('order', 'none1'): HALF, ('order', 'none2'): HALF, ('order', 'cut'): -1})}


def need(ok, what):
    if not ok:
        bad.append(what)
        print('РАСХОЖДЕНИЕ:', what)


def close(a, b, eps=1e-6):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= eps)


def exact_p(d, grid=1e-5):
    """Точное двустороннее p перестановки знаков: свёртка на целой сетке."""
    k = [abs(int(round(x / grid))) for x in d if abs(x) > grid / 2]
    if not k:
        return 1.0
    top = sum(k)
    f = np.zeros(2 * top + 1)
    f[top] = 1.0
    for q in k:
        g = np.zeros_like(f)
        g[q:] += f[:len(f) - q] / 2
        g[:len(f) - q] += f[q:] / 2
        f = g
    obs = abs(int(round(sum(d) / grid)))
    slack = len(k)                                                       # округление каждого слагаемого до сетки
    lo = max(0, obs - slack)
    return float(min(1.0, f[:top - lo + 1].sum() + f[top + lo:].sum())) if lo else 1.0


def integrity(t, first):
    n, pre = 0, f"{t['seed']}|{Q.FILL}|"

    def same(key, prompt):
        nonlocal n
        if key in first:
            n += 1
            need(hashlib.sha256(prompt.encode('utf-8')).hexdigest() == first[key]['prompt_sha256'], 'поручение изменено: ' + key)
    same(pre + 'one:high|1', P.one(t))
    for c in Q.CUTS:
        a = f'{pre}{c}:{Q.EFFORT}|'
        for j in range(1, 5):
            same(f'{a}h{j}', P.head(t, c, j))
        if all(f'{a}h{j}' in first for j in range(1, 5)):
            notes = [P.parse_note(first[f'{a}h{j}']['result'])[0] for j in range(1, 5)]
            for role, say in Q.ROLES.items():
                same(a + role, Q.chair(t, notes, say))
            same(a + 'ask', Q.ask(t, notes))
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--runs', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--seeds')
    a = ap.parse_args()
    cfg, res = json.load(open(a.config, encoding='utf-8')), json.load(open(a.analysis, encoding='utf-8'))
    first, _ = R1.read(a.runs)
    rows, sha, asks = {}, 0, {'order': [], 'link': []}
    for s in W.parse_seeds(a.seeds or cfg['seeds']):
        t = Q.task(s)
        sha += integrity(t, first)
        best, x = R1.argmax(R1.truth_of(t)), {}
        for c in Q.CUTS:
            for r in Q.ROLES:
                q = first.get(f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|{r}')
                g = R1.answer(q['result'], t['sites']) if q else None
                if g and g[2] is not None:
                    y = float(g[0] == best)
                    x[c, r] = dict(y=y, p=g[2], b=(1 - g[2]) ** 2 if y else g[2] ** 2, g=math.log1p(R1.top_gap(g[1])) if len(g[1]) == 6 else None)
        if len(x) == 8:
            rows[s] = x
            for c in Q.CUTS:
                q = first.get(f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|ask')
                m = Q.parse_ask(q['result']) if q else None
                if m is not None:
                    asks[c].append(m)
    n = len(rows)
    need(n == res['n'], f'задач {n} против {res["n"]}')
    need(sorted(map(str, rows)) == sorted(res['tasks']), 'состав задач')
    p, mine = {}, {}
    for k, (what, w) in WEIGHTS.items():
        d = np.array([math.fsum(v * x[cell][what] for cell, v in w.items()) for x in rows.values()])
        h = 1.959963984540054 * math.sqrt(((d - d.mean()) ** 2).sum() / (n - 1) / n)
        p[k] = exact_p(list(d))
        mine[k] = (float(d.mean()), float(d.mean() - h), float(d.mean() + h))
        q = res['tests'][k]
        need(close(q['diff'], mine[k][0]) and close(q['ci'][0], mine[k][1]) and close(q['ci'][1], mine[k][2]), f'{k}: разность или интервал')
        need(abs(q['p'] - p[k]) <= 5 * math.sqrt(max(p[k] * (1 - p[k]), 1e-9) / cfg['nperm']) + 3 / cfg['nperm'] + 0.002 * p[k], f'{k}: p {q["p"]} против точного {p[k]}')
    pair = [[(x['order', 'none1'][z] + x['order', 'none2'][z] - x['link', 'none1'][z] - x['link', 'none2'][z]) / 2 for z in ('p', 'g')] for x in rows.values()
            if all(x[c, r]['g'] is not None for c in Q.CUTS for r in ('none1', 'none2'))]
    u, v = (np.array(z) - np.mean(z) for z in zip(*pair))
    den, m8, q = math.sqrt((u * u).sum() * (v * v).sum()), len(u), res['tests']['T8']
    if den:
        r8, rng, big = float((u * v).sum() / den), np.random.default_rng(77), 100000
        hit = sum(int((np.abs(v[rng.random((5000, m8)).argsort(1)] @ u / den) >= abs(r8) - 1e-9).sum()) for _ in range(big // 5000))
        p['T8'] = (hit + 1) / (big + 1)
        half = 1.959963984540054 / math.sqrt(m8 - 3)
        mine['T8'] = (r8, math.tanh(math.atanh(r8) - half), math.tanh(math.atanh(r8) + half))
        need(q['n'] == m8 and all(close(a_, b_) for a_, b_ in zip((q['diff'], *q['ci']), mine['T8'])), 'T8: связь или интервал')
        need(abs(q['p'] - p['T8']) <= 5 * math.sqrt(max(p['T8'] * (1 - p['T8']), 1e-9) * (1 / big + 1 / cfg['nperm'])) + 3 / big + 3 / cfg['nperm'], f'T8: p {q["p"]} против {p["T8"]}')
    else:
        p['T8'], mine['T8'] = 1.0, (0.0, -1.0, 1.0)
    order, run, lab = sorted(p, key=lambda k: p[k]), 0.0, {}
    for i, k in enumerate(order):
        run = max(run, min(1.0, p[k] * (len(p) - i)))
        lim = next(q['sesoi'] for q in cfg['tests'] if q['name'] == k)
        lab[k] = ('А' if mine[k][0] > 0 else 'Б') if run < cfg['alpha'] and mine[k][0] else 'мал' if mine[k][2] < lim else 'не решено'
        need(lab[k] == res['tests'][k]['label'], f'{k}: метка {res["tests"][k]["label"]} против {lab[k]} (точное p по Холму {run:.4g})')
    no = {'Б', 'мал'}
    three = [lab['T1'], lab['T2'], lab['T3']]
    h = 'опровергнута' if lab['T4'] == 'А' or no & set(three) else 'подтверждена' if three == ['А'] * 3 and lab['T4'] in no else 'подтверждена частично' if 'А' in three else 'не решено'
    need(h == res['verdicts']['hypothesis'], f'вердикт {res["verdicts"]["hypothesis"]} против {h}')
    two = [lab['T7'], lab['T8']]
    h2 = 'опровергнута' if no & set(two) else 'подтверждена' if two == ['А', 'А'] else 'подтверждена частично' if 'А' in two else 'не решено'
    need(h2 == res['verdicts']['hypothesis2'], f'вердикт 2 {res["verdicts"]["hypothesis2"]} против {h2}')
    for c in Q.CUTS:
        for r in Q.ROLES:
            v, q = [x[c, r] for x in rows.values()], res['cells'][c][r]
            for name, key in (('solved', 'y'), ('conf', 'p'), ('brier', 'b')):
                need(close(q[name], math.fsum(z[key] for z in v) / n), f'{c} {r}: {name}')
    if 'ask' in res['more'] and asks['order'] and asks['link']:
        o, li = np.array(asks['order']), np.array(asks['link'])
        need(close(res['more']['ask']['auc'], float((np.sign(o[:, None] - li[None, :]).mean() + 1) / 2)), 'прямой вопрос: AUC')
    # описательные числа, на которые ссылается отчёт: сдвиги от фраз, T7 в логитах и при равных отрывах, счёт if/unless, одна голова
    arr, more = lambda c, r, z: np.array([x[c, r][z] for x in rows.values()]), res['more']
    logit = lambda v: np.log(np.clip(v, 0.02, 0.98)) - np.log(1 - np.clip(v, 0.02, 0.98))
    for f in ('whole', 'cut'):
        for c in Q.CUTS:
            need(close(more['shift'][f][c]['diff'], float((2 * arr(c, f, 'p') - arr(c, 'none1', 'p') - arr(c, 'none2', 'p')).mean() / 2)), f'сдвиг уверенности {f} {c}')
    up = {c: logit(arr(c, 'whole', 'p')) - logit(arr(c, 'none1', 'p')) / 2 - logit(arr(c, 'none2', 'p')) / 2 for c in Q.CUTS}
    need(close(more['T7_logit']['diff'], float((up['link'] - up['order']).mean())), 'T7 в логитах')
    full = [x for x in rows.values() if all(x[c, r]['g'] is not None for c in Q.CUTS for r in ('none1', 'none2'))]
    if more['T7_equal_gap']:
        wt = WEIGHTS['T7'][1]
        left = np.array([[1.0, sum((1 if c == 'order' else -1) * x[c, r]['g'] / 2 for c in Q.CUTS for r in ('none1', 'none2'))] for x in full])
        need(close(more['T7_equal_gap']['rest'], float(np.linalg.lstsq(left, np.array([sum(w * x[cell]['p'] for cell, w in wt.items()) for x in full]), rcond=None)[0][0])), 'T7 при равных отрывах')
    # T7 при равной исходной уверенности: общий наклон внутри групп (Фриш — Во), коэффициент — разность средних подъёмов с поправкой на разность уровней
    got = []
    for a_, b_ in (('none1', 'none2'), ('none2', 'none1')):
        L_, U_ = {c: arr(c, a_, 'p') for c in Q.CUTS}, {c: arr(c, 'whole', 'p') - arr(c, b_, 'p') for c in Q.CUTS}
        down = sum(((L_[c] - L_[c].mean()) ** 2).sum() for c in Q.CUTS)
        k_ = sum(((L_[c] - L_[c].mean()) * (U_[c] - U_[c].mean())).sum() for c in Q.CUTS) / down if down else 0.0
        got.append(U_['link'].mean() - U_['order'].mean() - k_ * (L_['link'].mean() - L_['order'].mean()))
    need(not down or close(more['T7_equal_level']['diff'], float(np.mean(got)), 1e-5), 'T7 при равной исходной уверенности')
    pull = lambda c, r, z: np.array([x[c, r][z] for x in full])
    rho = lambda u_, v_: float(np.cov(u_, v_)[0, 1] / math.sqrt(np.var(u_, ddof=1) * np.var(v_, ddof=1))) if np.ptp(u_) > 0 and np.ptp(v_) > 0 else 0.0
    for c in Q.CUTS:
        need(close(more['T8_within'][c]['diff'], rho(pull(c, 'none1', 'p') + pull(c, 'none2', 'p'), pull(c, 'none1', 'g') + pull(c, 'none2', 'g'))), f'связь с отрывом внутри {c}')
    for a_, b_ in (('none1', 'none2'), ('none2', 'none1')):
        need(close(more['T8_cross'][f'{a_}/{b_}'] or 0.0, rho(pull('order', a_, 'p') - pull('link', a_, 'p'), pull('order', b_, 'g') - pull('link', b_, 'g'))), f'перекрёстная связь {a_}/{b_}')
    need(close(more['T7_other_phrase']['diff'], float((arr('link', 'cut', 'p') - arr('order', 'cut', 'p')).mean() - (arr('link', 'none1', 'p') + arr('link', 'none2', 'p') - arr('order', 'none1', 'p') - arr('order', 'none2', 'p')).mean() / 2)), 'T7 для фразы «разрезаны»')
    cue = {c: np.array([sum(re.split(r'[^a-z]+', P.parse_note(first[f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|h{j}']['result'])[0].lower()).count(z) for j in range(1, 5) for z in ('if', 'unless')) for s in rows]) for c in Q.CUTS}
    need(close(more['cue']['right'], float(((cue['order'] >= cfg['cue_threshold']).mean() + (cue['link'] < cfg['cue_threshold']).mean()) / 2)), f'счёт if/unless: {cue}')
    solo = []
    for s in rows:
        q = first.get(f'{s}|{Q.FILL}|one:high|1')
        t = Q.task(s)
        g = R1.answer(q['result'], t['sites']) if q else None
        if g and g[2] is not None:
            solo.append((float(g[0] == R1.argmax(R1.truth_of(t))), g[2]))
    if 'one' in more:
        need(len(solo) == more['one']['n'] and close(more['one']['solved'], sum(y for y, _ in solo) / len(solo)) and close(more['one']['brier'], sum((y - z) ** 2 for y, z in solo) / len(solo)), 'одна голова')
    print(f'задач {n}, поручений сверено {sha}, точные p: {({k: float(f"{v:.3g}") for k, v in p.items()})}, метки {lab}, вердикты «{h}» и «{h2}»; расхождений {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
