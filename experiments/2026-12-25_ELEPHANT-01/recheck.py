#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: пересчёт итогов другим кодом. Из опыта берутся только тексты записок (elephant_world.make → render), вторая проверка правды
(elephant_check, читает текст) и тексты поручений; разбор ответов, правда, меры, p, поправка Холма, метки и вердикты — свои. Сверяет с json анализа.

  python3 recheck.py --config CONFIG.json --runs DIR --analysis FILE.json      — код 0, если расхождений нет

Что сверяется: для каждой ветви — число задач, доля решённых, средняя уверенность, завышение, цена; для каждой проверки — разность, числа
«лучше» и «хуже», p (у перестановок — своя оценка Монте-Карло, допуск — пять ст. ошибок), скорректированное p, метка; вердикты гипотез; равнозначность.
Плюс сохранность: sha256 каждого поручения из журнала вызовов равен sha256 поручения, собранного заново из зерна и записанных записок."""
import argparse
import glob
import gzip
import hashlib
import json
import math
import os
import random
import re
import sys
from fractions import Fraction

import elephant_check as C
import elephant_prompts as P
import elephant_world as W

bad = []


def need(ok, what):
    if not ok:
        bad.append(what)
        print('РАСХОЖДЕНИЕ:', what)


def close(a, b, eps=1e-6):
    return (a is None and b is None) or (a is not None and b is not None and abs(a - b) <= eps)


def read(run):
    first, spend = {}, {}
    for p in sorted(glob.glob(os.path.join(run, 'calls.jsonl*'))):
        with (gzip.open(p, 'rt', encoding='utf-8') if p.endswith('.gz') else open(p, encoding='utf-8')) as f:
            for x in f:
                r = json.loads(x)
                spend[r['key']] = spend.get(r['key'], 0.0) + (r.get('cost') or 0.0)
                if r['status'] == 'ответ':
                    first.setdefault(r['key'], r)
    return first, spend


def answer(text, sites):
    """Свой разбор: последний кусок текста, где есть "site"; имя, вероятность и итоги — регулярными выражениями."""
    text = text or ''
    i = text.rfind('"site"')
    if i < 0:
        return None
    m = re.match(r'"site"\s*:\s*"([^"]*)"', text[i:])
    name = {s.lower(): s for s in sites}.get(m.group(1).strip().lower()) if m else None
    if name is None:
        return None
    start = text.rfind('"totals"', 0, i)
    tot = {}
    if start >= 0:
        for s in sites:
            q = re.search(rf'"{s}"\s*:\s*(-?\d+(?:\.\d+)?)\s*[,}}]', text[start:i], flags=re.I)
            if q:
                tot[s] = float(q.group(1))
    q = re.search(r'"p_best"\s*:\s*(\d*\.?\d+)', text[max(start, 0):])
    p = float(q.group(1)) if q else None
    return name, tot, p if p is not None and 0 <= p <= 1 else None


def truth_of(t):
    return C.totals_from_text(W.render(t['memos']), t['sites'])


def argmax(d):
    m = max(d.values())
    return sorted(k for k in d if d[k] == m)[0]


def group_vote(xs, sites):
    xs = [x for x in xs if x]
    if not xs:
        return None
    votes = {}
    for x in xs:
        votes.setdefault(x[0], []).append(x[2] or 0.0)
    top = max(len(v) for v in votes.values())
    cand = {k: sum(v) for k, v in votes.items() if len(v) == top}
    m = max(cand.values())
    win = next(x[0] for x in xs if x[0] in cand and cand[x[0]] == m)             # при равенстве — у кого меньше номер
    p = sum((x[2] or 0.0) if x[0] == win else (1 - (x[2] or 0.0)) / (len(sites) - 1) for x in xs) / len(xs)
    tw = [x[1][win] for x in xs if x[0] == win and win in x[1]]
    return win, ({win: sum(tw) / len(tw)} if tw else {}), p


def rows(cfg, first, spend):
    out, sha_n = {}, 0
    for cell, c in cfg['cells'].items():
        out[cell] = {a: {} for a in c['arms']}
        for s in W.parse_seeds(c['seeds']):
            t = W.make(s, fill=c['fill'], **c['world'])
            tr = truth_of(t)
            b = argmax(tr)
            scale = max(tr.values()) - sum(tr.values()) / len(tr)
            pre = f"{s}|{c['fill']}|"
            sha_n += integrity(t, pre, first)
            for arm in c['arms']:
                kind, eff = arm.split(':')
                heads = ['h1', 'h2', 'h3', 'h4']
                if kind == 'one':
                    keys = [pre + arm + '|1']
                elif kind.startswith('vote'):
                    keys = [f'{pre}one:{eff}|{i}' for i in range(1, int(kind[4:]) + 1)]
                elif kind == 'talk':
                    keys = [f'{pre}order:{eff}|{h}' for h in heads] + [f'{pre}{arm}|{h}' for h in heads + ['chair']]
                else:
                    keys = [f'{pre}{arm}|{h}' for h in heads + ['chair']]
                if any(k not in first for k in keys):
                    continue
                if kind.startswith('vote'):
                    a = group_vote([answer(first[k]['result'], t['sites']) for k in keys], t['sites'])
                else:
                    a = answer(first[keys[-1]]['result'], t['sites'])
                money = sum(spend[k] for k in keys)
                if a is None:
                    out[cell][arm][s] = (0, 0.0, 0.0, money)
                else:
                    ov = (a[1][a[0]] - tr[a[0]]) / scale if a[0] in a[1] else 0.0
                    out[cell][arm][s] = (int(a[0] == b), a[2] or 0.0, min(3.0, max(-3.0, ov)), money)
    return out, sha_n


def integrity(t, pre, first):
    """Поручения из журнала — ровно те, что собираются из зерна и из записанных записок."""
    n = 0
    note = lambda arm, j: P.parse_note(first[f'{pre}{arm}|h{j}']['result'])[0]
    for k in [k for k in first if k.startswith(pre)]:
        _, _, arm, role = k.split('|')
        kind, eff = arm.split(':')
        if kind == 'one':
            text = P.one(t, int(role))
        elif role in ('h1', 'h2', 'h3', 'h4'):
            j = int(role[1])
            text = P.head2(t, 'order', j, [note(f'order:{eff}', i) for i in range(1, 5)]) if kind == 'talk' else P.head(t, kind, j)
        else:
            text = P.chair(t, [note(arm, i) for i in range(1, 5)], drop=int(role[4]) if role.startswith('drop') else None)
        need(hashlib.sha256(text.encode('utf-8')).hexdigest() == first[k]['prompt_sha256'], f'поручение {k}')
        n += 1
    return n


def sign_p(b, c):
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(Fraction(math.comb(n, i), 2 ** n) for i in range(min(b, c) + 1))
    return float(min(Fraction(1), 2 * tail))


def flip_p(d, reps, seed):
    d = [x for x in d if x]
    if not d:
        return 1.0
    rng, obs, hit = random.Random(seed), abs(sum(d)), 0
    for _ in range(reps):
        w = rng.getrandbits(len(d))
        hit += abs(sum(x if w >> i & 1 else -x for i, x in enumerate(d))) >= obs - 1e-9
    return (hit + 1) / (reps + 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--runs', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--reps', type=int, default=20000)
    a = ap.parse_args()
    cfg, res = json.load(open(a.config, encoding='utf-8')), json.load(open(a.analysis, encoding='utf-8'))
    first, spend = read(a.runs)
    R, sha_n = rows(cfg, first, spend)
    checked = 0
    for cell, arms in R.items():
        for arm, r in arms.items():
            if not r:
                need(arm not in res['cells'][cell], f'{cell}/{arm}: в анализе есть, здесь пусто')
                continue
            q, v = res['cells'][cell][arm], list(r.values())
            for name, i in (('solved', 0), ('conf', 1), ('over', 2), ('cost', 3)):
                need(close(sum(x[i] for x in v) / len(v), q[name]), f'{cell}/{arm}: {name}')
                checked += 1
            need(len(v) == q['n'], f'{cell}/{arm}: число задач')
    ps, mine = {}, {}
    for q in cfg['tests']:
        A, B = R[q['cell']][q['a']], R[q['cell']][q['b']]
        ids = sorted(A.keys() & B.keys())
        if not ids:
            continue
        i = {'solved': 0, 'over': 2}.get(q['measure'])
        f = (lambda x: x[1] - x[0]) if i is None else (lambda x, i=i: x[i])
        d = [f(A[s]) - f(B[s]) for s in ids]
        z = res['tests'][q['name']]
        need(close(sum(d) / len(d), z['diff']), f"{q['name']}: разность")
        if q['measure'] == 'solved':
            b, c = sum(x > 0 for x in d), sum(x < 0 for x in d)
            need((b, c) == (z['better'], z['worse']), f"{q['name']}: числа пар")
            p = sign_p(b, c)
            need(close(p, z['p'], 1e-9), f"{q['name']}: p")
        else:
            u = 1 / a.reps + 1 / cfg['nperm']                                   # обе оценки — Монте-Карло: допуск — пять ст. ошибок разности
            need(close(flip_p(d, a.reps, 7), z['p'], 5 * math.sqrt(z['p'] * (1 - z['p']) * u) + u), f"{q['name']}: p перестановки")
            p = z['p']                                                          # для Холма — число анализа: своё лишь оценка с допуском
        ps[q['name']] = p
        mine[q['name']] = (q, sum(d), sum(A[s][3] for s in ids), sum(B[s][3] for s in ids))
        checked += 3
    left, floor, marks = len(ps), 0.0, {}
    for name in sorted(ps, key=lambda k: (ps[k], k)):
        floor = max(floor, min(1.0, left * ps[name]))
        left -= 1
        need(close(floor, res['tests'][name]['p_holm'], 1e-9), f'{name}: поправка Холма')
        q, total, ca, cb = mine[name]
        m = 'не различены' if floor >= cfg['alpha'] or total == 0 else 'Б' if total < 0 else \
            'А, но дороже' if q.get('budget') and ca > 1.05 * cb else 'А'
        need(m == res['tests'][name]['mark'], f'{name}: метка')
        marks.setdefault(q['hyp'], []).append(m)
        checked += 2
    for h, m in marks.items():
        v = 'опровергнута' if 'Б' in m else 'подтверждена' if set(m) == {'А'} else 'подтверждена частично' if 'А' in m else 'не решено'
        need(v == res['verdicts'][h], f'{h}: вердикт')
        checked += 1
    for q in cfg.get('same', []):
        A, B = R[q['cell']][q['a']], R[q['cell']][q['b']]
        ids = A.keys() & B.keys()
        if ids:
            n = len(ids)
            x, y = (sum(A[s][0] > B[s][0] for s in ids) + 1) / (n + 2), (sum(A[s][0] < B[s][0] for s in ids) + 1) / (n + 2)
            h = 1.959963984540054 * math.sqrt((x + y - (x - y) ** 2) / (n + 2))
            lo, hi = x - y - h, x - y + h
            m = 'разницы нет' if abs(lo) < q['margin'] and abs(hi) < q['margin'] else 'разница есть' if lo > 0 or hi < 0 else 'не решено'
            need(m == res['same'][q['name']]['mark'], f"{q['name']}: равнозначность")
            checked += 1
    print(f'пересчёт другим кодом: сверено чисел {checked}, поручений {sha_n}; расхождений {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
