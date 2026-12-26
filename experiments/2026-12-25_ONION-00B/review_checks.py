#!/usr/bin/env python3
"""ONION-00B: пересчёты по замечаниям независимой проверки отчёта (REVIEW-REPORT.md). Всё это сделано после данных; ответ правила от них не меняется.
1) Помеченная правка снимается целиком, а не только строки её крупнейшего файла (marked.py снимал один файл). Отдельно - одна правка app.murinelauncher на 2,4 млн строк.
2) Доли общего, посчитанные по всем программам вместе, рядом с медианами по назначениям; широкая мера, где единица - шаг главной ветви.
   Семь спутников здесь не разыгрываются: вероятность, что общий сосед попал в семёрку, берётся по формуле.
3) Длина правок: сколько добавленного лежит в коротких и в длинных. 4) Счёт без предела 2 МБ, где вложенная библиотека программы kew снова не её код. 5) Строки с пометкой ИИ за три года.
Вызов: review_checks.py <папка вывода> <папка gha_out>"""
import collections, glob, json, os, sys
import numpy as np, analyze as Z, marked, nolimit_study as NL
from nocmarked import rest
HERE = os.path.dirname(os.path.abspath(__file__)); ONE = ('app.murinelauncher', 136); STEPS = 'широко по шагам'; LENGTHS = [10, 100, 1000]

def whole(M, only=None):
    """пометки, по которым правка снимается целиком; only - так снимается одна правка (программа, номер), остальные - как в marked.py"""
    return [dict(m, строк_в_файле=10 ** 9) if m['что'] == 'правка' and (only is None or (m['программа'], m['правка']) == only) else m for m in M]

def chances(N, k=Z.MATES):
    """T[m] - вероятность, что среди k случайных из N есть хотя бы один из m отмеченных"""
    T = np.zeros(N + 1)
    for m in range(N + 1): T[m] = 1 - np.prod([max(0, N - m - j) / (N - j) for j in range(k)])
    return T

class Exact(Z.Shared):
    """то же, что Z.Shared, но вместо сотни случайных семёрок - точная вероятность; добавлена широкая мера по шагам"""
    def lines(s, i, pool, rng=None):
        r = s.R[i]; pool = np.asarray(pool); N = len(pool); T = chances(N); none = np.zeros(N, bool); own, step = s.own['версии'][i], [c[7] for c in r['commits']]; A, As, B, Bs = {}, {}, {}, {}
        for u, d in (('версии', A), ('версии по шагам', As)):
            for c, v in s.vec[u][i]: d[c] = d.get(c, none) | v[pool]
        loc = np.array([s.ids[x] for x in r['syms']], int); Q = s.new[np.ix_(pool, loc)]; G = Q | s.had[np.ix_(pool, loc)]
        for g, c in enumerate(r['first']):
            B[c] = B.get(c, none) | Q[:, g]; B_s = step[c]; Bs[B_s] = Bs.get(B_s, none) | Q[:, g]
        p = lambda D, w: float(sum(w[c] * T[int(v.sum())] for c, v in D.items())); join = lambda X, Y: {c: X.get(c, none) | Y.get(c, none) for c in {**X, **Y}}; w2 = s.own['версии по шагам'][i]
        o = dict(все=float(own.sum()), имена_всего=0., готово=0., имена=0., версии=p(A, own)); o.update({'версии по шагам': p(As, w2), 'правки_с_именем': p(B, own), 'широко': p(join(A, B), own), STEPS: p(join(As, Bs), w2)}); extra = 0.
        for k in range(0, len(r['hits']), 2000):
            h = r['hits'][k:k + 2000]; w = np.array([x[2] for x in h], float); cat = np.concatenate([x[1] for x in h]).astype(int); off = np.cumsum([0] + [len(x[1]) for x in h])[:-1]
            q, g = np.logical_or.reduceat(Q[:, cat], off, 1), np.logical_or.reduceat(G[:, cat], off, 1); a = np.stack([A.get(x[0], none) for x in h], 1)
            o['имена_всего'] += float(w.sum()); o['имена'] += float(w @ T[q.sum(0)]); o['готово'] += float(w @ T[g.sum(0)]); extra += float(w @ (T[(q | a).sum(0)] - T[a.sum(0)]))
        o['версии_или_имена'] = o['версии'] + extra; return o

def top(kind, R, end=False):
    """верхнее число всеми способами и ответ правила: та же дорога, что в analyze.study, без общих перемен"""
    X = sorted((r for r in R if r['kind'] == kind and Z.status(r) is None and r.get('окно_лет', 3) == 3), key=lambda r: r['n']); fam = Z.families(X); live = [Z.alive(r, end) for r in X]; n = len(X); lv = np.flatnonzero(live); rng = np.random.default_rng(Z.SEED)
    S = list(Z.sets_of(X, fam, range(n), sorted({p for r in X for p in r['наборы']}), live).values()); W = np.zeros((Z.BOOT, n)); W[:, lv] = rng.multinomial(len(lv), np.full(len(lv), 1 / len(lv)), Z.BOOT); one = np.array(live, float); pr = [Z.pairs(r)[0] for r in X]; o = {}
    for v in Z.VARIANTS: a, b, t, _ = Z.summaries([p[v][0] for p in pr], np.array([p[v][1] for p in pr], float) * one, S, W); o[v] = dict(по_наборам=Z.interval(*a), по_программам=Z.interval(*b), все_вместе=Z.interval(*t))
    say = lambda v: Z.verdict(list(o[v].values()), [[None] * 3] * 3); return dict(живых=len(lv), наборов=len(S), правило=say('все'), верх=o, было_бы={v: say(v) for v in Z.VARIANTS}, верхний_край={v: max(x[2] for x in o[v].values()) for v in Z.VARIANTS})

def shares(kind, R, only=None):
    """доли общего на одном и том же составе программ: медиана по назначениям, все вместе; в размерах; разность с другими назначениями"""
    X = sorted((r for r in R if r['kind'] == kind and Z.status(r) is None and r.get('окно_лет', 3) == 3), key=lambda r: r['n']); fam = Z.families(X); live = [Z.alive(r) for r in X]; n = len(X); lv = np.flatnonzero(live); rng = np.random.default_rng(Z.SEED)
    W = np.zeros((Z.BOOT, n)); W[:, lv] = rng.multinomial(len(lv), np.full(len(lv), 1 / len(lv)), Z.BOOT); num, den = np.array([sum(c[1] for c in r['commits']) for r in X], float), np.array([r['L0']['own'] for r in X], float)
    sets = Z.sets_of(X, fam, range(n), sorted({p for r in X for p in r['наборы']}), live); tongue = [max(r['langs'], key=r['langs'].get) if r['langs'] else '' for r in X]; sh = Exact(X); memo = {}
    def lines(i, pool, rng=None):
        k = i, tuple(int(j) for j in pool)
        if k not in memo: memo[k] = Exact.lines(sh, i, pool)
        return memo[k]
    sh.lines = lines; old, Z.KINDS = Z.KINDS, Z.KINDS + ([] if STEPS in Z.KINDS else [STEPS])
    try:
        with np.errstate(all='ignore'): a, info = Z.common(sets, X, fam, lv, tongue, W, num, den, sh, rng, only); b, _ = Z.common(sets, X, fam, lv, tongue, W, num, num, sh, rng, only)
    finally: Z.KINDS = old
    f = lambda k: dict(доля_по_назначениям=a[k]['того же назначения']['доля'], доля_все_вместе=b[k]['того же назначения']['размеров_все_вместе'], размеров_по_назначениям=a[k]['того же назначения']['размеров'], размеров_все_вместе=a[k]['того же назначения']['размеров_все_вместе'], доля_других_назначений=(a[k].get('других назначений') or {}).get('доля'), разность_долей=a[k].get('разность долей'))
    return dict(info, меры={k: f(k) for k in a})

def lengths(kind, R):
    """сколько добавленных строк лежит в правках разной длины; живые программы разбора"""
    a = np.array([c[1] for r in R if r['kind'] == kind and Z.status(r) is None and r.get('окно_лет', 3) == 3 and Z.alive(r) for c in r['commits'] if c[1] > 0], float); g = np.digitize(a, LENGTHS, right=True); return dict(правок=len(a), строк=int(a.sum()), медиана=float(np.median(a)), доля_строк=[float(a[g == k].sum() / a.sum()) for k in range(4)], доля_правок=[float((g == k).mean()) for k in range(4)])

def machine(kind, R):
    """строки с пометкой ИИ за три года и доля последнего года"""
    X = [r for r in R if r['kind'] == kind and Z.status(r) is None and r.get('окно_лет', 3) == 3 and Z.alive(r)]; C = [c for r in X for c in r['commits']]; t = sum(c[1] for c in C); return dict(доля_строк_с_пометкой=sum(c[1] for c in C if c[6] > 0) / t, доля_последнего_года=sum(c[1] for c in C if c[0] >= Z.YEAR_ENDS[1]) / t)

def main(O, G):
    J = lambda *p: json.load(open(os.path.join(HERE, *p))); P = lambda q: sorted(glob.glob(os.path.join(G, q, 'programs_*.json.xz'))); M, lst = J('blind', 'marks.json'), J('sample.json'); R, C = Z.complete(Z.load(P('onion00b_run_*')), lst), Z.complete(Z.load(P('onion00b_noc_*')), J('noc.json')); by = {(r['kind'], r['id']): r for r in R}
    alive_c = {(r['kind'], r['id']) for r in C if Z.status(r) is None}; Mc = [m for m in rest(M) if (m['род'], m['программа']) in alive_c]; one = [m for m in M if m['что'] == 'правка' and (m['программа'], m['правка']) == ONE]; assert len(one) == 1; out = {}
    def cut(R, marks): N, done = marked.strip(R, marks); assert done == len(marks); return N
    c = by['android', ONE[0]]['commits']; k = ONE[1]; whose = {}
    for kind in ('android', 'cli'):
        ed = {(m['программа'], m['правка']) for m in M if m['что'] == 'правка' and m['род'] == kind}; tot = lambda R: sum(x[1] for r in R if r['kind'] == kind and Z.status(r) is None and r.get('commits') for x in r['commits']); whose[kind] = dict(правок=len(ed), снято_было=tot(R) - tot(cut(R, M)), строк_в_них=sum(by[kind, p]['commits'][q][1] for p, q in ed), добавлено_всего=tot(R))
    out['одна_правка'] = dict(программа=ONE[0], правка=k, добавила=c[k][1], день=c[k][0], снималось=one[0]['строк_в_файле'], путь=one[0]['путь'], убрано_тем_же_числом=[[j, x[0]] for j, x in enumerate(c) if x[3] == c[k][1]], размер_программы=[by['android', ONE[0]][q]['own'] for q in ('L0', 'L1')]); out['помеченные_правки'] = whose
    runs = {'android': ('android', {'как в замере': R, 'без одной правки': cut(R, whole(one)), 'без помеченного: снят один файл правки': cut(R, M), 'без помеченного: правки сняты целиком': cut(R, whole(M))}), 'cli': ('cli', {'как в замере': R, 'без помеченного: снят один файл правки': cut(R, M), 'без помеченного: правки сняты целиком': cut(R, whole(M))}),
            'android без C и C++': ('android', {'как в замере': C, 'без одной правки': cut(C, whole(one)), 'без помеченного: снят один файл правки': cut(C, Mc), 'без помеченного: одна правка целиком': cut(C, whole(Mc, ONE)), 'без помеченного: правки сняты целиком': cut(C, whole(Mc))})}
    out['верх'] = {k: {t: top(kind, x) for t, x in v.items()} for k, (kind, v) in runs.items()}; out['живые к концу'] = {t: top('android', x, True) for t, x in runs['android'][1].items()}
    N = Z.load(P('onion00b_nolimit')); keep = [r for r in N if r['id'] != 'kew']; own = [r for r in N if r['id'] in ('zpaqfranz', 'org.forkgram.messenger')]; assert len(N) - len(keep) == 1 and len(own) == 2; qjs = [dict(что='правка', род='android', программа='org.forkgram.messenger', правка=115, строк_в_файле=61041)]
    nl = lambda new, marks=(): cut(Z.complete(NL.merge(Z.load(P('onion00b_run_*')), new)[0], lst), list(marks)); L = {'всё, что длиннее 2 МБ': nl(N), 'то же, но у kew вложенная библиотека не её код': nl(keep), 'только собственные длинные файлы': nl(own, qjs)}
    out['без предела 2 МБ'] = {k: {t: {q: x[q] for q in ('живых', 'правило')} | dict(верх=x['верх']['все']) for t, x in ((t, top(k, r)) for t, r in L.items())} for k in ('android', 'cli')}
    out['длина_правок'] = dict(границы=LENGTHS, **{k: lengths(k, R) for k in ('android', 'cli')}); out['пометка_ИИ'] = {k: machine(k, R) for k in ('android', 'cli')}
    out['доли'] = {'android': shares('android', R), 'cli': shares('cli', R), 'android kotlin и java': shares('android', R, 'jvm'), 'android без C и C++': shares('android', C)}
    S = json.load(open(os.path.join(G, 'onion00b_analysis', 'summary.json'))); same = lambda a, b, t: all(abs(x - y) <= t * abs(y) for x, y in zip(a, b))      # сверка с замером: точки те же, края - те же или почти (у командной строки другой ряд случайных чисел)
    for k, t in (('android', 1e-9), ('cli', .05)):
        for v in Z.VARIANTS:
            for q, x in S[k]['верх'][v].items(): y = out['верх'][k]['как в замере']['верх'][v][q]; assert same(y[:1], x[:1], 1e-9) and same(y, x, t), (k, v, q, x, y)
        for m in Z.KINDS:
            x, y = S[k]['общее'][m]['того же назначения'], out['доли'][k]['меры'][m]; d = abs(x['доля'][0] - y['доля_по_назначениям'][0]), abs(x['размеров_все_вместе'][0] - y['размеров_все_вместе'][0]); print('разыгранные семёрки и формула:', k, m, [round(z, 4) for z in d]); assert max(d) < .02, (k, m, d)
    json.dump(out, open(os.path.join(O, 'review.json'), 'w'), ensure_ascii=False, indent=1)
    f = lambda x: ' '.join('-' if z is None else f'{z:.3f}' for z in x)
    for k, v in list(out['верх'].items()) + [('android живые к концу', out['живые к концу'])]:
        for t, x in v.items(): print(k, '|', t, '|', x['правило'], '|', *(f(y) + ' ;' for y in x['верх']['все'].values()), '| край по способам', {q: round(z, 3) for q, z in x['верхний_край'].items()})
    for k, v in out['доли'].items():
        print('==', k, {q: v[q] for q in ('наборов', 'программ')})
        for m, x in v['меры'].items(): print(f'{m:18s}', ' | '.join(f'{q}: {f(y)}' for q, y in x.items() if y))
    print(json.dumps({q: out[q] for q in ('одна_правка', 'помеченные_правки', 'без предела 2 МБ', 'длина_правок', 'пометка_ИИ')}, ensure_ascii=False, indent=1))

if __name__ == '__main__': main(*sys.argv[1:3])
