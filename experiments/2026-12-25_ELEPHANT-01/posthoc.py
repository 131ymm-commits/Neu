#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01, ПОСТ-ХОК: придуман после того, как я увидел итог теста и прочитал ответы одной головы на очень длинной папке. Вердиктов не меняет, опорой не считается.

  python3 posthoc.py --results ../../gha_out/elephant01_analyze/results.json --runs test --config config_test.json --out posthoc.json
1. Уверенность двух групп на одних и тех же задачах: ошибается ли увереннее та, у которой связи разрезаны.
2. Что будет, если выбирать между двумя ветвями по заявленной уверенности.
3. Видна ли ошибка по заявленному отрыву и по уверенности (AUROC: верный ответ получает большее число чаще неверного).
4. Одна голова на очень длинной папке: где она сама сказала, что не посчитала (уверенность не выше 0,2), и где работала долго.
5. Удаление участника: доли с интервалами по задачам.
6. Объясняет ли заявленный отрыв разницу уверенности двух групп: разность при равном отрыве (прямая «уверенность ~ отрыв + группа» и сравнение внутри полос отрыва).
7. Проверка замечаний заседания 98: пара «одна голова и разрез поперёк», разные зёрна, цена без двух оборванных ответов, мощность X5 на уровне 0,05, уверенность председателя, которому сказали, что записки нет."""
import argparse
import json
import os
import random
import statistics as st

import numpy as np

import elephant_analyze as A
import elephant_prompts as P
import elephant_world as W

REPS = int(os.environ.get('REPS', 20000))


def boot(units, f, seed):
    """Процентильный интервал 95 % бутстрепа по задачам."""
    rng, v = random.Random(seed), []
    for _ in range(REPS):
        x = f([units[rng.randrange(len(units))] for _ in units])
        if x is not None:
            v.append(x)
    v.sort()
    return [v[int(.025 * len(v))], v[int(.975 * len(v)) - 1]] if v else None


def auroc(rows):
    """rows — (число, верно ли). Доля пар «верный, неверный», где у верного число больше; равные — пополам."""
    a, b = [x for x, y in rows if y], [x for x, y in rows if not y]
    if not a or not b:
        return None
    return sum((x > z) + .5 * (x == z) for x in a for z in b) / (len(a) * len(b))


def main():
    ap = argparse.ArgumentParser()
    for k in ('results', 'runs', 'config', 'out'):
        ap.add_argument('--' + k, required=True)
    a = ap.parse_args()
    r = json.load(open(a.results, encoding='utf-8'))
    T, res = r['tasks'], {}

    O, L, H = 'order:medium', 'link:medium', 'one:high'
    res['conf'] = {}
    for c in T:
        o, k = T[c][O], T[c][L]
        ids = sorted(o)
        d = [o[i]['p'] - k[i]['p'] for i in ids]
        w = [i for i in ids if k[i]['y'] and not o[i]['y']]
        res['conf'][c] = dict(n=len(ids), order=st.mean(o[i]['p'] for i in ids), link=st.mean(k[i]['p'] for i in ids), diff=st.mean(d), ci=boot(d, st.mean, 1),
                              order_surer=sum(x > 0 for x in d), ties=sum(x == 0 for x in d), only_link_right=len(w),
                              order_when_wrong=st.mean(o[i]['p'] for i in w), link_when_right=st.mean(k[i]['p'] for i in w), order_surer_there=sum(o[i]['p'] > k[i]['p'] for i in w))

    res['pick'] = {}
    for c in T:
        for x, z in ((O, L), (H, L), (H, O)):
            u = [((T[c][x][i]['p'], T[c][x][i]['y']), (T[c][z][i]['p'], T[c][z][i]['y'])) for i in sorted(T[c][x])]
            pick = [s[1] if s[0] > q[0] else q[1] if q[0] > s[0] else (s[1] + q[1]) / 2 for s, q in u]
            best = max((x, z), key=lambda m: st.mean(T[c][m][i]['y'] for i in T[c][m]))
            res['pick'][f'{c}: {x} и {z}'] = dict(n=len(u), by_conf=st.mean(pick), first=st.mean(s[1] for s, _ in u), second=st.mean(q[1] for _, q in u), any_right=st.mean(max(s[1], q[1]) for s, q in u),
                                                  best=best, vs_best=st.mean(p - T[c][best][i]['y'] for p, i in zip(pick, sorted(T[c][x]))),
                                                  ci=boot([p - T[c][best][i]['y'] for p, i in zip(pick, sorted(T[c][x]))], st.mean, 2), split=sum(s[1] != q[1] for s, q in u))

    res['signs'] = {}
    for c in T:
        for m in T[c]:
            v = [T[c][m][i] for i in sorted(T[c][m])]
            right, wrong = sum(x['y'] for x in v), sum(not x['y'] for x in v)
            if min(right, wrong) < 5:
                continue
            g = [(-x['gap'], x['y']) for x in v if x['gap'] is not None]
            p = [(x['p'], x['y']) for x in v]
            res['signs'][f'{c}: {m}'] = dict(right=right, wrong=wrong, conf=auroc(p), conf_ci=boot(p, auroc, 3), small_gap=auroc(g), small_gap_ci=boot(g, auroc, 4),
                                             gap_right=st.median(x['gap'] for x in v if x['y'] and x['gap'] is not None), gap_wrong=st.median(x['gap'] for x in v if not x['y'] and x['gap'] is not None))

    res['at_equal_gap'] = {}
    band = (0, 15, 30, 60, 1e9)
    for c in T:
        ids = [i for i in sorted(T[c][O]) if T[c][O][i]['gap'] is not None and T[c][L][i]['gap'] is not None]
        x = np.array([[[T[c][m][i]['gap'], T[c][m][i]['p']] for m in (O, L)] for i in ids], float)                 # задача × (поперёк, по связям) × (отрыв, уверенность)
        def adj(v):
            g, y, d = v[:, :, 0].ravel(), v[:, :, 1].ravel(), np.tile([1.0, 0.0], len(v))
            return np.linalg.lstsq(np.column_stack([np.ones_like(g), g, d]), y, rcond=None)[0]
        rng = np.random.default_rng(8)
        reps = np.array([adj(x[rng.integers(0, len(x), len(x))]) for _ in range(min(REPS, 5000))])
        b, rows = adj(x), []
        for lo, hi in zip(band, band[1:]):
            q = [x[(x[:, j, 0] >= lo) & (x[:, j, 0] < hi), j, 1] for j in (0, 1)]
            rows.append([lo, len(q[0]), float(q[0].mean()) if len(q[0]) else None, len(q[1]), float(q[1].mean()) if len(q[1]) else None])
        both = [k for k in rows if k[1] and k[3]]
        w = [k[1] * k[3] / (k[1] + k[3]) for k in both]
        res['at_equal_gap'][c] = dict(n=len(ids), raw=float((x[:, 0, 1] - x[:, 1, 1]).mean()), per_10=float(b[1] * 10), at_equal=float(b[2]), ci=[float(z) for z in np.quantile(reps[:, 2], [.025, .975])],
                                      in_bands=float(np.average([k[2] - k[4] for k in both], weights=w)), bands=rows)

    one, link = T['XL'][H], T['XL'][L]
    ids, mid = sorted(one), st.median(x['out'] for x in one.values())
    parts = {'сказала, что не посчитала (уверенность не выше 0,2)': [i for i in ids if one[i]['p'] <= .2], 'остальные': [i for i in ids if one[i]['p'] > .2],
             'короткие ответы': [i for i in ids if one[i]['out'] < mid], 'длинные ответы': [i for i in ids if one[i]['out'] >= mid]}
    res['xl'] = {k: dict(n=len(v), one=sum(one[i]['y'] for i in v), link=sum(link[i]['y'] for i in v), only_link=sum(link[i]['y'] > one[i]['y'] for i in v), only_one=sum(link[i]['y'] < one[i]['y'] for i in v),
                         p=A.mcnemar(sum(link[i]['y'] > one[i]['y'] for i in v), sum(link[i]['y'] < one[i]['y'] for i in v)), out=st.median(one[i]['out'] for i in v), conf=st.mean(one[i]['p'] for i in v), seeds=v) for k, v in parts.items()}

    cfg = json.load(open(a.config, encoding='utf-8'))
    (recs, _), cell = A.load(a.runs), cfg['cells']['S']
    res['removal'] = {}
    for m in (O, L):
        v = []
        for s in W.parse_seeds(cell['seeds']):
            v.append((T['S'][m][str(s)]['y'], A.removal(W.make(s, fill=cell['fill'], **cell['world']), recs, m)))
        fix = lambda u: (lambda q: st.mean(q) if q else None)([y for f, d in u if not f for y in d])
        hurt = lambda u: (lambda q: 1 - st.mean(q) if q else None)([y for f, d in u if f for y in d])
        net = lambda u: st.mean(st.mean(d) - f for f, d in u)
        res['removal'][m] = dict(wrong_cases=sum(len(d) for f, d in v if not f), fixed=fix(v), fixed_ci=boot(v, fix, 5), right_cases=sum(len(d) for f, d in v if f), spoiled=hurt(v), spoiled_ci=boot(v, hurt, 6),
                                 same_as_registered=[sum(d[j] > f for f, d in v for j in range(W.PARTS)) == r['removal']['S'][m]['helped'], sum(d[j] < f for f, d in v for j in range(W.PARTS)) == r['removal']['S'][m]['hurt']],
                                 net=net(v), net_ci=boot(v, net, 7), each=[[sum(d[j] for f, d in v if not f), sum(1 - d[j] for f, d in v if f)] for j in range(W.PARTS)])
    # 7. по замечаниям совета
    res['council'] = q = {}
    for c in T:
        ids = sorted(T[c][H])
        d = [T[c][H][i]['p'] - T[c][O][i]['p'] for i in ids]
        w = [i for i in ids if T[c][H][i]['y'] and not T[c][O][i]['y']]
        q[f'{c}: одна голова минус разрез поперёк, уверенность'] = dict(diff=st.mean(d), ci=boot(d, st.mean, 1), only_one_right=len(w), order_surer_there=sum(T[c][O][i]['p'] > T[c][H][i]['p'] for i in w))
    q['разных зёрен там, где права только группа по связям'] = dict(cases=sum(x['only_link_right'] for x in res['conf'].values()), seeds_n=len({i for c in T for i in T[c][O] if T[c][L][i]['y'] and not T[c][O][i]['y']}))
    long2 = ('2012', '2024')
    rest = [one[i] for i in one if i not in long2]
    lk = [link[i] for i in link if i not in long2]
    q['цена X5 без зёрен 2012 и 2024'] = dict(one=st.mean(x['cost'] for x in rest), link=st.mean(x['cost'] for x in lk), one_base=st.mean(x['base'] for x in rest), link_base=st.mean(x['base'] for x in lk),
                                              base_ratio=st.mean(x['base'] for x in lk) / st.mean(x['base'] for x in rest), these_two=[one[i]['cost'] for i in long2], their_input=[one[i]['inp'] for i in long2], input_rest=st.mean(x['inp'] for x in rest))
    from math import comb, log2
    n, pb, pc = 32, .95 * .20, .80 * .05
    pw = sum(comb(n, b) * comb(n - b, c) * pb ** b * pc ** c * (1 - pb - pc) ** (n - b - c) for b in range(n + 1) for c in range(n + 1 - b) if b > c and A.mcnemar(b, c) <= .05)
    q['X5 на уровне 0,05'] = dict(power=pw, bits=log2(pw / .05))
    for m in (O, L):
        v = []
        for s in W.parse_seeds(cell['seeds']):
            t, full = W.make(s, fill=cell['fill'], **cell['world']), T['S'][m][str(s)]
            v.append((full['p'], full['y'], [(x['p'], x['y']) for x in (A.judge(t, P.parse_answer(recs[f"{s}|{cell['fill']}|{m}|drop{j}"]['result'], t['sites'])) for j in range(1, W.PARTS + 1))]))
        ch = lambda u, k: (lambda z: st.mean(z) if z else None)([p - f for f, y, ds in u for p, g in ds if k(y, g)])
        r_ = dict(conf_all=st.mean(f for f, _, _ in v), conf_less=st.mean(p for _, _, ds in v for p, _ in ds), solved_less=st.mean(g for _, _, ds in v for _, g in ds))
        for name, k in (('change', lambda y, g: True), ('still_right', lambda y, g: y and g), ('became_wrong', lambda y, g: y and not g)):
            r_[name], r_[name + '_ci'], r_[name + '_n'] = ch(v, k), boot(v, lambda u: ch(u, k), 9), sum(bool(k(y, g)) for _, y, ds in v for _, g in ds)
        q[f'председатель без одной записки, {m}'] = r_

    with open(a.out, 'w', encoding='utf-8') as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for k, x in res.items():
        print('==', k)
        for n, q in x.items():
            print(' ', n, json.dumps({i: (round(j, 3) if isinstance(j, float) else [round(z, 3) if isinstance(z, float) else [round(y, 2) if isinstance(y, float) else y for y in z] if isinstance(z, list) else z for z in j] if isinstance(j, list) else j) for i, j in q.items() if i != 'seeds'}, ensure_ascii=False))


if __name__ == '__main__':
    main()
