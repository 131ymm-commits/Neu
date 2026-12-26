#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: мощность и ложный уровень — той же функцией вердикта, что в анализе (elephant_analyze.compare, holm, mark, verdicts).

  python3 elephant_power.py --config CONFIG.json --scenarios SCENARIOS.json --reps 4000 --out FILE.json

SCENARIOS: {имя: {"solve": {папка: {ветвь: доля решённых}}, "conf": {папка: {ветвь: [средняя уверенность, если решено; если нет]}},
                 "over": {папка: {ветвь: [среднее завышение, ст. откл.]}},
                 "cost": {папка: {ветвь: средняя цена, $}}, "rho": 0.3, "note": "..."}}.
Модель: у задачи одна трудность на все ветви папки (общая нормальная величина, доля rho дисперсии), ответ верен, если сумма трудности и
своего шума ниже порога, дающего нужную долю. Уверенность — бета-распределение со средним из сценария и разбросом 0,2; завышение нормальное,
от исхода не зависит (упрощение). Расход постоянный.
Папки независимы. Для скорости перестановка знаков заменена её нормальным приближением — t = Σd/√Σd² (проверено тестом: расхождение
с перестановкой не больше 0,01 на уровнях около 0,05 при n ≥ 30)."""
import argparse
import json
import math
from statistics import NormalDist

import numpy as np

import elephant_analyze as A
import elephant_world as W

ND = NormalDist()


def flip_normal(d):
    s2 = float((d * d).sum())
    return 1.0 if s2 == 0 else 2 * (1 - ND.cdf(abs(float(d.sum())) / math.sqrt(s2)))


def draw(rng, sc, cell, arms, n):
    """Исходы ветвей папки: {ветвь: (y, p, завышение)}."""
    rho, z = sc.get('rho', 0.3), rng.standard_normal(n)
    out = {}
    for a in arms:
        q = sc['solve'][cell][a]
        x = math.sqrt(rho) * z + math.sqrt(1 - rho) * rng.standard_normal(n)
        y = (x < (ND.inv_cdf(q) if 0 < q < 1 else (9 if q >= 1 else -9))).astype(int)
        hi, lo = sc['conf'][cell][a]
        m = np.clip(np.where(y == 1, hi, lo), 0.03, 0.97)
        k = np.maximum(m * (1 - m) / 0.04 - 1, 0.5)                           # разброс 0,2
        mu, sd = sc.get('over', {}).get(cell, {}).get(a, [0.0, 0.0])
        out[a] = (y, rng.beta(m * k, (1 - m) * k), mu + sd * rng.standard_normal(n))
    return out


def once(rng, cfg, sc):
    tests, draws = {}, {}
    for cell, c in cfg['cells'].items():
        arms = sorted({q[x] for q in cfg['tests'] + cfg.get('same', []) if q['cell'] == cell for x in ('a', 'b')})
        draws[cell] = draw(rng, sc, cell, arms, len(W.parse_seeds(c['seeds'])))
    for q in cfg['tests']:
        (ya, pa, va), (yb, pb, vb) = draws[q['cell']][q['a']], draws[q['cell']][q['b']]
        cost = sc['cost'][q['cell']]
        r = dict(q, cost_a=cost[q['a']], cost_b=cost[q['b']])
        if q['measure'] == 'solved':
            w, l = int((ya > yb).sum()), int((ya < yb).sum())
            r.update(diff=(w - l) / len(ya), p=A.mcnemar(w, l))
        else:
            d = (pa - ya) - (pb - yb) if q['measure'] == 'selfdec' else va - vb
            r.update(diff=float(d.mean()), p=flip_normal(d), self_a=float((pa - ya).mean()), self_b=float((pb - yb).mean()))
        tests[q['name']] = r
    for k, p in A.holm({k: r['p'] for k, r in tests.items()}).items():
        tests[k]['p_holm'] = p
    eq = {}
    for q in cfg.get('same', []):
        ya, yb = draws[q['cell']][q['a']][0], draws[q['cell']][q['b']][0]
        eq[q['name']] = A.same(q, dict(ci=A.paired_ci(int((ya > yb).sum()), int((ya < yb).sum()), len(ya))))
    return {k: A.mark(r, cfg['alpha']) for k, r in tests.items()}, A.verdicts(tests, cfg['alpha']), eq


def run(cfg, sc, reps, seed):
    rng = np.random.default_rng(seed)
    marks, vers, eqs = {}, {}, {}
    any_false = 0
    for _ in range(reps):
        m, v, e = once(rng, cfg, sc)
        for k, x in m.items():
            marks.setdefault(k, {}).setdefault(x, 0)
            marks[k][x] += 1
        for k, x in v.items():
            vers.setdefault(k, {}).setdefault(x, 0)
            vers[k][x] += 1
        for k, x in e.items():
            eqs.setdefault(k, {}).setdefault(x, 0)
            eqs[k][x] += 1
        any_false += any(x != 'не различены' for x in m.values())
    f = lambda d: {k: {x: round(n / reps, 4) for x, n in sorted(v.items(), key=lambda kv: -kv[1])} for k, v in d.items()}
    return dict(marks=f(marks), verdicts=f(vers), same=f(eqs), any_mark=round(any_false / reps, 4), note=sc.get('note', ''))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--scenarios', required=True)
    ap.add_argument('--reps', type=int, default=4000)
    ap.add_argument('--only')
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    cfg, scs = json.load(open(a.config, encoding='utf-8')), json.load(open(a.scenarios, encoding='utf-8'))
    res = {k: run(cfg, sc, a.reps, 20261225 + i) for i, (k, sc) in enumerate(scs.items()) if not a.only or k in a.only.split(',')}
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(dict(reps=a.reps, scenarios=res), f, ensure_ascii=False, indent=1)
    for k, r in res.items():
        print(f'== {k}: {r["note"]}\n   вердикты: {json.dumps(r["verdicts"], ensure_ascii=False)}\n   метки: {json.dumps(r["marks"], ensure_ascii=False)}\n'
              f'   равнозначность: {json.dumps(r["same"], ensure_ascii=False)}\n'
              f'   хоть одна метка: {r["any_mark"]}')
