#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: третий разбор — вопросы появились, когда писался отчёт. Вердиктов не меняет, веса не даёт.

  python3 posthoc3.py --runs test --seeds 3001-3060 --analysis results.json --out posthoc3.json

1. always — всегда говорить «связи целы» (или всегда «часть разрезана»), правда это или нет: Брайер против ответа без фразы и против верной фразы.
2. believer — на сколько T2 вообще могла вырасти: Брайер, если бы ложная фраза сдвигала уверенность так же сильно, как верная «связи целы» там, где они целы
   (s — этот средний сдвиг; «разрезаны» — на столько же вниз).
3. pick — решено, если из двух групп брать более уверенную, минус решено при выборе группы монетой; по фразам. rivals — папки, где права только группа с целыми
   связями (или только другая): сколько раз она увереннее.
4. auc — различает ли уверенность верные и неверные ответы внутри разреза с потерянными связями; интервал: точка ± z·ст. откл. бутстрепа по папкам.
5. each — T1 и T2 против каждого из двух ответов без фразы отдельно; одинаковы ли у этих двух ответов поручения.
6. named — подъём от верной фразы «связи целы» у тех, кто на неё ссылается (слово split вне строки JSON), и у остальных; у скольких папок подъём больше 0,1.
7. over — уверенность минус доля решённых: без фразы и с верной фразой.
8. rank — T8 на рангах (Спирмен)."""
import argparse
import json
import math
import re
import statistics as st

import numpy as np

import e2_prompts as Q
from e2_prompts import W
import e2_analyze as E
import elephant_analyze as A

ROLES = {'без фразы': lambda c: ('none1', 'none2'), 'верная': lambda c: (Q.TRUE[c],), 'ложная': lambda c: (Q.FALSE[c],), 'всегда целы': lambda c: ('whole',), 'всегда разрезаны': lambda c: ('cut',)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True)
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    with open(a.analysis, encoding='utf-8') as f:
        res = json.load(f)
    recs, _ = A.load(a.runs)
    seeds = [s for s in W.parse_seeds(a.seeds) if s not in res['dropped'] + res['incomplete']]
    X = [E.one_task(Q.task(s), recs) for s in seeds]
    assert len(X) == res['n']
    b = lambda x, name: st.mean(x['cells'][c][r]['b'] for c in Q.CUTS for r in ROLES[name](c)) if name != 'без фразы' else st.mean(E.none(x['cells'][c], 'b') for c in Q.CUTS)
    out = dict(n=len(X), brier={k: st.mean(b(x, k) for x in X) for k in ROLES})
    out['always'] = {f'{k} против {z}': E.line([b(x, z) - b(x, k) for x in X]) for k in ('всегда целы', 'всегда разрезаны') for z in ('без фразы', 'верная')}      # больше нуля — первое точнее

    s = st.mean(x['cells']['link']['whole']['p'] - E.none(x['cells']['link'], 'p') for x in X)
    moved = lambda x, c, d: st.mean((min(1, max(0, x['cells'][c][r]['p'] + d)) - x['cells'][c][r]['y']) ** 2 - x['cells'][c][r]['b'] for r in ('none1', 'none2'))
    up, down = st.mean(moved(x, 'order', s) for x in X), st.mean(moved(x, 'link', -s) for x in X)
    out['believer'] = dict(shift=s, order=up, link=down, T2_if_whole_believed=up / 2, T2_if_both_believed=(up + down) / 2, T2_seen=res['tests']['T2']['diff'], T2_ci=res['tests']['T2']['ci'])

    def rows(name):
        """Для папки: [(ответ группы с целыми связями, ответ группы с разрезанными)] при данной фразе."""
        L, O = ROLES[name]('link'), ROLES[name]('order')
        return lambda x: [(x['cells']['link'][i], x['cells']['order'][j]) for i, j in zip(L, O)]
    out['pick'], out['rivals'] = {}, {}
    for k in ROLES:
        v = [rows(k)(x) for x in X]
        got, coin = [st.mean(E.pick(i, j) for i, j in z) for z in v], [st.mean((i['y'] + j['y']) / 2 for i, j in z) for z in v]
        out['pick'][k] = dict(solved=st.mean(got), coin=st.mean(coin), diff=E.line([g - c for g, c in zip(got, coin)]))
        z = [(i, j) for y in v for i, j in y]
        for who, only in (('права только с целыми', [(i['p'], j['p']) for i, j in z if i['y'] and not j['y']]), ('права только с разрезанными', [(j['p'], i['p']) for i, j in z if j['y'] and not i['y']])):
            out['rivals'].setdefault(k, {})[who] = dict(n=len(only), right_surer=sum(p > q for p, q in only), wrong_surer=sum(q > p for p, q in only))

    rng, n = np.random.default_rng(20261225), len(X)
    out['auc'] = {}
    for c in Q.CUTS:
        for k in ('без фразы', 'верная', 'ложная'):
            def at(i):
                v = []
                for r in ROLES[k](c):
                    w = [X[q]['cells'][c][r] for q in i]
                    v.append(E.auc([z['p'] for z in w if z['y']], [z['p'] for z in w if not z['y']]))
                return None if None in v else st.mean(v)
            p = at(range(n))
            bs = [q for q in (at(rng.integers(0, n, n)) for _ in range(1000)) if q is not None]
            sd = float(np.std(bs, ddof=1)) if len(bs) > 1 else None
            out['auc'][f'{c}, {k}'] = dict(auc=p, ci=[p - A.Z * sd, p + A.Z * sd] if p is not None and sd else None, wrong=[sum(not x['cells'][c][r]['y'] for x in X) for r in ROLES[k](c)])

    out['each'] = {z: dict(T1=E.line([st.mean(x['cells'][c][z]['b'] - x['cells'][c][Q.TRUE[c]]['b'] for c in Q.CUTS) for x in X]),
                           T2=E.line([st.mean(x['cells'][c][Q.FALSE[c]]['b'] - x['cells'][c][z]['b'] for c in Q.CUTS) for x in X])) for z in ('none1', 'none2')}
    key = lambda s, c, r: recs[f'{s}|{Q.FILL}|{c}:{Q.EFFORT}|{r}']
    out['same_prompts'] = sum(key(s, c, 'none1')['prompt_sha256'] == key(s, c, 'none2')['prompt_sha256'] for s in seeds for c in Q.CUTS)

    lift = [x['cells']['link']['whole']['p'] - E.none(x['cells']['link'], 'p') for x in X]
    says = [bool(re.search(r'\bsplit\b', key(s, 'link', 'whole')['result'].rsplit('{', 1)[0], re.I)) for s in seeds]
    yes, no = [d for d, q in zip(lift, says) if q], [d for d, q in zip(lift, says) if not q]
    se = math.sqrt(st.variance(yes) / len(yes) + st.variance(no) / len(no))
    d = st.mean(yes) - st.mean(no)
    twin = [abs(x['cells']['link']['none1']['p'] - x['cells']['link']['none2']['p']) for x in X]
    out['named'] = dict(yes=E.line(yes), no=E.line(no), diff=d, ci=[d - A.Z * se, d + A.Z * se], up_01=sum(q > 0.1 for q in lift), down_01=sum(q < -0.1 for q in lift), median=st.median(lift), twins_apart_01=sum(q > 0.1 for q in twin))

    out['over'] = {c: {k: E.line([st.mean(x['cells'][c][r]['p'] - x['cells'][c][r]['y'] for r in ROLES[k](c)) for x in X]) for k in ('без фразы', 'верная')} for c in Q.CUTS}

    v = [z for z in map(E.two_margins, X) if z]
    rank = lambda q: np.argsort(np.argsort(q, kind='stable'), kind='stable').astype(float)
    mid = lambda q: np.array([np.mean(rank(q)[np.array(q) == t]) for t in q])                                         # равным — средний ранг
    r = float(np.corrcoef(mid([p for p, _ in v]), mid([g for _, g in v]))[0, 1])
    h = A.Z / math.sqrt(len(v) - 3)
    out['rank'] = dict(n=len(v), r=r, ci=[math.tanh(math.atanh(r) - h), math.tanh(math.atanh(r) + h)])
    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
