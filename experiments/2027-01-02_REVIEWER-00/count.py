"""Сколько старых ошибок годны для опыта «совет против одного рецензента» (PLAN.md).

Запуск:
  python3 -B count.py sample МЕТКИ_ПАПКА ПУНКТЫ.json ВЫХОД.json   — сводка ответов голов и жребий двух выборок (сид 202701023)
  python3 -B count.py result labels.json read.json OUT.json       — оценка и интервал по моему чтению
  python3 -B count.py selftest
"""
import collections
import json
import os
import random
import re
import sys

import numpy as np

SEED = 202701023
NOT_TEAM = {'автор', 'код', 'сам', 'сессия', 'не сказано'}
DOC = re.compile(r'PREREG|предрегистрац|REPORT|[Оо]тч[её]т|черновик|заметк|docs/|[Пп]роект[а-я]* опыт|редакци|[Пп]лан|документ|текст|README|PRIORITY|реестр')


def usable(x):
    """Условия 1–4 плана по ответу головы."""
    return x['doc'] == 1 and x['sub'] == 1 and x['vis'] == 1 and x['who'] in NOT_TEAM


def strata(labels, text):
    """Два слоя для чтения: признанные годными; остальные, где документ упомянут. Третий, без документа, не читаю: в счёт он идёт нулём."""
    yes = sorted(i for i, x in labels.items() if usable(x))
    rest = sorted(i for i, x in labels.items() if not usable(x) and DOC.search(text[i]))
    other = sorted(i for i, x in labels.items() if not usable(x) and not DOC.search(text[i]))
    return yes, rest, other


def estimate(n_yes, n_rest, a, b, draws=20000, seed=SEED):
    """a, b — мои 0/1 по двум выборкам. Точка и 95 % интервал: бутстреп обеих выборок, с поправкой на то, что слой конечен."""
    a, b = np.array(a, float), np.array(b, float)
    point = n_yes * a.mean() + n_rest * b.mean()
    r = np.random.default_rng(seed)
    # конечный слой: сумма прочитанного известна, случайно только непрочитанное; доля в нём — бета(s + 1/2, n − s + 1/2), затем биномиальная выборка
    def total(n, v):
        s, m = v.sum(), len(v)
        p = r.beta(s + .5, m - s + .5, size=draws)
        return s + r.binomial(max(n - m, 0), p)
    t = total(n_yes, a) + total(n_rest, b)
    return dict(point=float(point), ci=[float(np.quantile(t, .025)), float(np.quantile(t, .975))], share_yes=float(a.mean()), share_rest=float(b.mean()),
                p_ge_100=float((t >= 100).mean()))


def strata_yes(d):
    return [i for i, x in d['labels'].items() if usable(x)]


def full(found, n_found, layers, draws=20000, seed=SEED):
    """Сверх плана: признанные годными прочитаны все, остальные — по слоям {слой: (сколько в слое, мои 0/1)}. Интервал — только за непрочитанное."""
    r = np.random.default_rng(seed); t = np.full(draws, float(found)); point = float(found); by = {}
    for k, (n, x) in sorted(layers.items()):
        s, m = sum(x), len(x)
        point += s + (n - m) * s / m
        t += s + (r.binomial(n - m, r.beta(s + .5, m - s + .5, size=draws)) if n > m else 0)
        by[k] = [n, m, s]
    return dict(found=[found, n_found], layers=by, point=point, median=float(np.median(t)), ci=[float(np.quantile(t, .025)), float(np.quantile(t, .975))], p_ge_100=float((t >= 100).mean()))


def visible(n, disc, alpha=.05, power=.8):
    """Наименьшая разница долей, которую знаковый тест на n ошибках увидит с мощностью 0,8, если ветви расходятся на доле disc ошибок. Точный счёт."""
    from math import comb
    pk = [comb(n, k) * disc ** k * (1 - disc) ** (n - k) for k in range(n + 1)]
    crit = []
    for k in range(n + 1):  # наименьшее c, при котором 2·P(X >= c | k, 1/2) <= alpha
        tail, c = 0., k + 1
        while c > 0 and 2 * (tail + comb(k, c - 1) * .5 ** k) <= alpha:
            tail += comb(k, c - 1) * .5 ** k; c -= 1
        crit.append(c)
    for d in range(1, int(disc * 1000) + 1):
        q = (1 + d / 1000 / disc) / 2
        if sum(pk[k] * sum(comb(k, x) * q ** x * (1 - q) ** (k - x) for x in range(crit[k], k + 1)) for k in range(n + 1)) >= power:
            return d / 1000
    return None


def load(folder):
    out = {}
    for f in sorted(os.listdir(folder)):
        if re.fullmatch(r'out\d+\.jsonl', f):
            for line in open(os.path.join(folder, f), encoding='utf-8'):
                if line.strip():
                    x = json.loads(line); out[x['id']] = x
    return out


def selftest():
    bad = 0

    def ok(name, cond):
        nonlocal bad
        bad += not cond
        print('да ' if cond else 'НЕТ', name)
    ok('совет и рецензент не годятся', not usable(dict(doc=1, sub=1, vis=1, who='совет')) and not usable(dict(doc=1, sub=1, vis=1, who='рецензент')))
    ok('автор годится', usable(dict(doc=1, sub=1, vis=1, who='автор')))
    ok('не в документе — нет', not usable(dict(doc=0, sub=1, vis=1, who='автор')))
    ok('не по существу — нет', not usable(dict(doc=1, sub=0, vis=1, who='автор')))
    ok('видна позже — нет', not usable(dict(doc=1, sub=1, vis=0, who='автор')))
    lab = {'1': dict(doc=1, sub=1, vis=1, who='сам'), '2': dict(doc=1, sub=1, vis=1, who='совет'), '3': dict(doc=0, sub=1, vis=1, who='сам')}
    ok('слои', strata(lab, {'1': 'отчёт', '2': 'в PREREG', '3': 'код упал'}) == (['1'], ['2'], ['3']))
    e = estimate(100, 1000, [1] * 15 + [0] * 15, [0] * 30)
    ok('точка', abs(e['point'] - 50) < 1e-9)
    ok('интервал вокруг точки', e['ci'][0] < 50 < e['ci'][1])
    ok('нули в остальных — не ноль ошибок', e['ci'][1] > 75)
    # покрытие: настоящий счёт известен
    r = np.random.default_rng(1); hit = 0; T = 300
    for k in range(T):
        y = (r.random(120) < .55).astype(int); z = (r.random(600) < .05).astype(int)
        e = estimate(120, 600, r.choice(y, 30, replace=False), r.choice(z, 30, replace=False), draws=1500, seed=k)
        hit += e['ci'][0] <= y.sum() + z.sum() <= e['ci'][1]
    ok(f'покрытие 95 % интервала на искусственных журналах: {hit}/{T}', hit / T >= .92)
    f = full(60, 228, dict(A=(39, [1] * 2 + [0] * 37), B=(400, [0] * 50)))
    ok('прочитанный слой входит числом, непрочитанный — интервалом', f['point'] == 62 and f['ci'][0] >= 62 and 65 < f['ci'][1] < 90)
    hit = 0
    for k in range(T):
        z = {c: (r.random(n) < p).astype(int) for c, n, p in (('A', 40, .1), ('B', 400, .01), ('C', 180, .03))}
        e = full(60, 228, {c: (len(y), list(r.choice(y, min(40, len(y)), replace=False))) for c, y in z.items()}, draws=1500, seed=k)
        hit += e['ci'][0] <= 60 + sum(y.sum() for y in z.values()) <= e['ci'][1]
    ok(f'покрытие второго интервала: {hit}/{T}', hit / T >= .92)
    print('ошибок', bad); return bad


if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'selftest':
        sys.exit(1 if selftest() else 0)
    if cmd == 'sample':
        labels = load(sys.argv[2]); items = {x['id']: x for x in json.load(open(sys.argv[3], encoding='utf-8'))}
        assert set(labels) == set(items), (len(labels), len(items), sorted(set(items) ^ set(labels))[:10])
        text = {i: x['title'] + ' ' + x['lead'] + ' ' + x['text'] for i, x in items.items()}
        yes, rest, other = strata(labels, text); r = random.Random(SEED)
        s1, s2 = sorted(r.sample(yes, min(30, len(yes)))), sorted(r.sample(rest, 30))
        who = collections.Counter(x['who'] for x in labels.values() if x['doc'] and x['sub'] and x['vis'])
        out = dict(items=len(items), usable_by_heads=len(yes), rest_with_document=len(rest), other=len(other), who_among_doc_sub_vis=dict(who),
                   usable_unsaid=sum(labels[i]['who'] == 'не сказано' for i in yes), sample_yes=s1, sample_rest=s2, labels=labels)
        json.dump(out, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
        print({k: v for k, v in out.items() if k != 'labels'})
    if cmd == 'result':
        d = json.load(open(sys.argv[2], encoding='utf-8')); m = json.load(open(sys.argv[3], encoding='utf-8')); v = m['verdicts']
        res = dict(plan={}, full={}, why=dict(collections.Counter(v[i]['why'] for i in strata_yes(d) if not v[i]['generous'])),
                   why_soft=dict(collections.Counter(v[i]['why'] for i in strata_yes(d) if v[i]['generous'] and not v[i]['strict'])))
        for key in ('strict', 'generous'):
            a = [v[i][key] for i in d['sample_yes']]; b = [v[i][key] for i in d['sample_rest']]
            res['plan'][key] = estimate(d['usable_by_heads'], d['rest_with_document'], a, b) | dict(read_yes=[sum(a), len(a)], read_rest=[sum(b), len(b)])
            res['full'][key] = full(sum(v[i][key] for i in strata_yes(d)), len(strata_yes(d)),
                                    {k: (n, [v[i][key] for i in m['layer_read'][k]]) for k, n in m['layers'].items()})
        n = res['full']['strict']['found'][0] + res['full']['strict']['layers']['A'][2]
        res['visible'] = {str(k): [visible(k, .3), visible(k, .4)] for k in (28, 40, n, 100)}
        json.dump(res, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(res, ensure_ascii=False, indent=1))
