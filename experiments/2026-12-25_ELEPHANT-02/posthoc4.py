#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: четвёртый разбор — проверка замечаний совета 100 своим кодом. Вердиктов не меняет, веса не даёт.

  python3 posthoc4.py --runs test --seeds 3001-3060 --analysis results.json --out posthoc4.json

1. const — база «одно число»: уверенность для всех папок равна средней доле решённых прошлого опыта (config.json, archive). Брайер против председателя (без фразы,
   с верной фразой) и против кода, который по счёту if/unless ставит одно из двух чисел.
2. add — простая прибавка: ответы без фразы при целых связях плюс средний подъём от верной фразы, без самой фразы.
3. half — половина T2 на разрезанных связях: что дала бы такая же вера ложной фразе «связи целы», против того, что вышло.
4. level — T7 при равном исходном уровне с поправкой на шум уровня. Наклон подъёма по уровню: 1 + b = cov(с фразой, среднее двух ответов без фразы) / cov(ответ 1, ответ 2);
   шум двух ответов считается независимым. Наклон общий, по одной группе, по другой, у каждой свой (сравнение посередине между уровнями).
Интервалы: разности средних — точка ± z·ст. откл./√n; level — точка ± z·ст. откл. бутстрепа по папкам (5000 повторов, зерно 20261225)."""
import argparse
import json
import statistics as st

import numpy as np

import e2_prompts as Q
from e2_prompts import W
import e2_analyze as E
import elephant_analyze as A

NONE = ('none1', 'none2')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', default='config.json')
    ap.add_argument('--runs', required=True)
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with open(a.config, encoding='utf-8') as f:
        cfg = json.load(f)
    with open(a.analysis, encoding='utf-8') as f:
        res = json.load(f)
    recs, _ = A.load(a.runs)
    X = [E.one_task(Q.task(s), recs) for s in W.parse_seeds(a.seeds) if s not in res['dropped'] + res['incomplete']]
    assert len(X) == res['n']
    say = {'без фразы': lambda c: NONE, 'с верной фразой': lambda c: (Q.TRUE[c],)}
    one = st.mean(cfg['archive'].values())
    code = lambda x, c: cfg['archive']['order' if x['cue'][c] >= cfg['cue_threshold'] else 'link']
    mean = lambda x, k, f: st.mean(f(c, x['cells'][c][r]) for c in Q.CUTS for r in say[k](c))
    out = dict(n=len(X), one=one, const={})
    for k in say:
        own = [mean(x, k, lambda c, z: z['b']) for x in X]
        put = [mean(x, k, lambda c, z: (one - z['y']) ** 2) for x in X]
        two = [mean(x, k, lambda c, z: (code(x, c) - z['y']) ** 2) for x in X]
        out['const'][k] = dict(own=st.mean(own), one=st.mean(put), code=st.mean(two), own_minus_one=E.line([p - q for p, q in zip(own, put)]), one_minus_code=E.line([p - q for p, q in zip(put, two)]),
                               share_of_code_gain=(st.mean(own) - st.mean(put)) / (st.mean(own) - st.mean(two)))

    s = st.mean(x['cells']['link']['whole']['p'] - E.none(x['cells']['link'], 'p') for x in X)
    moved = lambda x, c: st.mean((min(1, x['cells'][c][r]['p'] + s) - x['cells'][c][r]['y']) ** 2 for r in NONE)
    plus, told = [moved(x, 'link') for x in X], [x['cells']['link']['whole']['b'] for x in X]
    out['add'] = dict(shift=s, plus=st.mean(plus), told=st.mean(told), diff=E.line([p - q for p, q in zip(plus, told)]))
    want = [moved(x, 'order') - E.none(x['cells']['order'], 'b') for x in X]
    seen = [x['cells']['order']['whole']['b'] - E.none(x['cells']['order'], 'b') for x in X]
    out['half'] = dict(believed=st.mean(want), seen=E.line(seen), diff=E.line([p - q for p, q in zip(want, seen)]))

    v = np.array([[[x['cells'][c][r]['p'] for r in ('none1', 'none2', 'whole')] for c in ('order', 'link')] for x in X])         # папка × группа × ответ

    def level(i):
        w = v[i]
        top, low = [], []
        for g in (0, 1):
            one_, two_, tell = w[:, g, 0], w[:, g, 1], w[:, g, 2]
            low.append(np.cov(one_, two_)[0, 1])
            top.append(np.cov(tell, (one_ + two_) / 2)[0, 1])
        start = (w[:, :, 0] + w[:, :, 1]) / 2
        lift = (w[:, :, 2] - start).mean(axis=0)
        gap, raw = start[:, 0].mean() - start[:, 1].mean(), lift[1] - lift[0]                                                     # насколько увереннее группа с разрезанными связями; T7
        b = dict(pooled=sum(top) / sum(low) - 1, order=top[0] / low[0] - 1, link=top[1] / low[1] - 1)
        at = {k: raw + z * gap for k, z in b.items()}
        at['own'] = (at['order'] + at['link']) / 2
        return [raw, gap, *b.values(), b['link'] - b['order'], *at.values(), -raw / gap]
    names = ['T7', 'gap', 'slope_pooled', 'slope_order', 'slope_link', 'slope_diff', 'at_pooled', 'at_order', 'at_link', 'at_own', 'slope_pure']         # slope_pure — наклон, при котором T7 целиком сближение
    rng, n = np.random.default_rng(20261225), len(v)
    point, sd = level(np.arange(n)), np.std([level(rng.integers(0, n, n)) for _ in range(5000)], axis=0, ddof=1)
    out['level'] = {k: dict(diff=float(p), ci=[float(p - A.Z * h), float(p + A.Z * h)]) for k, p, h in zip(names, point, sd)}
    out['level']['twins'] = {c: float(np.corrcoef(v[:, g, 0], v[:, g, 1])[0, 1]) for g, c in enumerate(('order', 'link'))}
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
