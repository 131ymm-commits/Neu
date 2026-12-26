#!/usr/bin/env python3
"""ONION-00B, ступень 3: разбор. Вызов: analyze.py <папка вывода> <список.json> <programs_*.json.xz ...>
Определения и правило чтения - PLAN.md. Из выводов этой программы ничего не выбирается: все сводки печатаются целиком."""
import collections, json, lzma, os, sys
import numpy as np

MIN_S, MAX_CLI, MIN_SET, MATES, DRAWS, BOOT, SEED, LO, HI, Z = 500, 20_000, 8, 7, 100, 2000, 20261225, 3.0, 13.0, 1.96
MIN_SET, MATES = int(os.environ.get('O00B_MIN_SET', MIN_SET)), int(os.environ.get('O00B_MATES', MATES))      # меньше - только в пробе
ALIVE0, LIVE_FROM = 1640995200, 1735689600     # 01.01.2022 и 01.01.2025: за 23 месяца до начала и до конца окна
PRICE = {'сайты': (2.9 - 1) / (1 - 380 / 936), 'код статей': (1.7 - 1) / (1 - 380 / 936)}      # 3,20 и 1,18: порог при самой дешёвой постройке (2608.29310, таблицы 2 и 15); экономию мерили на сайтах
YEAR_ENDS = [366, 731]                       # дни от начала окна: 01.12.2024 и 01.12.2025
VARIANTS = ['все', 'новые', 'шаги главной ветви', 'итоговая разница', 'без правок больше половины программы', 'темп последнего года ×3', 'с разметкой экранов', 'с тестами']

# ---------------------------------------------------------------- программы
def load(files):
    R = []
    for f in files: R += json.loads(lzma.open(f).read())
    return R

def complete(R, L):
    """программа списка, о которой нет записи (не пришла часть, задание прервано), - сбой, а не пустое место"""
    have = {(r['kind'], r['url']) for r in R}; assert len(have) == len(R), 'одна программа встретилась дважды'; assert have <= {(x['род'], x['url']) for x in L}, 'запись о программе не из списка'
    return R + [dict(id=x['id'], n=x['n'], url=x['url'], kind=x['род'], наборы=x['наборы'], назначения=x['назначения'], живая=x['живая'], снята=x.get('снята', False), err='сбой: записи нет') for x in L if (x['род'], x['url']) not in have]

def families(R):
    """семья - один владелец хранилища или общий корень истории (ответвление)"""
    up = list(range(len(R)))
    def f(x):
        while up[x] != x: up[x] = up[up[x]]; x = up[x]
        return x
    seen = {}
    for i, r in enumerate(R):
        for k in ['/'.join(r['url'].lower().split('/')[2:4])] + (r.get('roots') or []):
            if k in seen: up[f(i)] = f(seen[k])
            else: seen[k] = i
    return [f(i) for i in range(len(R))]

def status(r):
    """почему программа в разбор не идёт; None - идёт"""
    if r.get('err'): return r['err']
    s = r['L0'].get('own', 0)
    if s < MIN_S: return f'меньше {MIN_S} строк в начале окна'
    if r['kind'] == 'cli' and s > MAX_CLI: return f'больше {MAX_CLI} строк в начале окна'
    return None

def alive(r, end=False):
    """живая на начало окна - последняя правка не старше 23 месяцев; end - живая к концу окна (первая редакция плана: отбор по исходу, завышает)"""
    if not end: return r['t_base'] >= ALIVE0
    return bool(r['живая']) if r['kind'] == 'android' else r['t_head'] >= LIVE_FROM

def pairs(r):
    """по каждому способу: (добавлено, размер)"""
    C = np.array(r['commits'], float).reshape(-1, 8); S = float(r['L0']['own']); a = C[:, 1]; A = a.sum(); g = r['строк_git'] or 1; y = np.digitize(C[:, 0], YEAR_ENDS); L = r['Ly']
    o = {'все': (A, S), 'новые': (C[:, 2].sum(), S), 'шаги главной ветви': (A * r['строк_ветви'] / g, S), 'итоговая разница': (A * r['строк_итога'] / g, S), 'без правок больше половины программы': (a[a <= S / 2].sum(), S),
         'темп последнего года ×3': (3 * a[y == 2].sum(), float(L[2])), 'с разметкой экранов': (A + C[:, 5].sum(), S + r['L0'].get('layout', 0)), 'с тестами': (A + C[:, 4].sum(), S + r['L0'].get('test', 0))}
    return o, [(a[y == k].sum(), float(L[k])) for k in range(3)], [(a[(y == k) & (C[:, 6] > 0)].sum(), a[y == k].sum()) for k in range(3)]

# ---------------------------------------------------------------- сводки и интервалы
def wmedian(x, w):
    """медиана с целыми весами (повторами); x упорядочен. x: n, w: B x n"""
    c = np.cumsum(w, 1); n = c[:, -1:]; lo = (c > (n - 1) // 2).argmax(1); hi = (c > n // 2).argmax(1); return (x[lo] + x[hi]) / 2

def summaries(num, den, sets, W):
    """три сводки: медиана по наборам (в наборе - сумма добавленного на сумму размеров), медиана по программам, все программы вместе; точка и повторы бутстрепа"""
    num, den = np.asarray(num, float), np.asarray(den, float); M = np.zeros((len(sets), len(num))); [M.__setitem__((k, s), 1) for k, s in enumerate(sets)]
    ok = den > 0; r = np.where(ok, num / np.where(ok, den, 1), 0); o = np.flatnonzero(ok)[np.argsort(r[ok], kind='stable')]
    with np.errstate(invalid='ignore', divide='ignore'):
        P = (M @ num) / (M @ den); B = (W * num) @ M.T / ((W * den) @ M.T)
        a = (float(np.median(P)), np.nanmedian(B, 1)) if len(sets) else (float('nan'), np.full(len(W), np.nan))
    return a, (float(np.median(r[ok])), wmedian(r[o], W[:, o])), (float(num[ok].sum() / den[ok].sum()), (W @ (num * ok)) / (W @ den)), P

def interval(pt, reps, log=True):
    """точка ± 1,96 стандартного отклонения повторов; для отношений - в логарифмах (решение CLAUDE.md, M4)"""
    reps = reps[np.isfinite(reps)]
    if not len(reps) or not np.isfinite(pt): return [pt, None, None]
    if not log or pt <= 0 or (reps <= 0).any(): d = Z * reps.std(ddof=1); return [pt, pt - d, pt + d]
    d = Z * np.log(reps).std(ddof=1); return [pt, float(pt * np.exp(-d)), float(pt * np.exp(d))]

def verdict(top, low, lost=0.):
    """правило чтения, назначенное до данных. top, low - сводки (по наборам, по программам, все вместе), каждая [точка, низ, верх]; lost - доля сбоев"""
    if lost > .25: return 'замер неполный'
    if all(x[2] is not None and x[2] < LO for x in top): return 'закрыт'
    if all(x[1] is not None and x[1] > HI for x in low): return 'правдоподобен'
    return 'не хватило точности' if all(x[0] < LO for x in top) else 'решают цена и доля общего'

# ---------------------------------------------------------------- общие перемены
code = lambda v: v[0] * 10 ** 7 + v[1]
class Shared:
    """что у программы общего со спутниками. Программы R уже отобраны; fam - их семьи"""
    def __init__(s, R):
        s.R = R; ids = {n: k for k, n in enumerate(sorted({x for r in R for x in r['syms']}))}; s.names = sorted(ids); s.ids = ids
        s.new = np.zeros((len(R), len(ids)), bool); s.had = np.zeros((len(R), len(ids)), bool)
        for i, r in enumerate(R): s.new[i, [ids[x] for x in r['syms']]] = 1; s.had[i, [ids[x] for x in r['sym0'] if x in ids]] = 1
        s.own, s.vec = {}, {}                                  # единица - правка (коммит) или шаг главной ветви (слияние целиком)
        for u, at in (('версии', lambda r: range(len(r['commits']))), ('версии по шагам', lambda r: [c[7] for c in r['commits']])):
            own = [np.bincount(list(at(r)) or [0], [c[1] for c in r['commits']] or [0], minlength=len(r['commits'])).astype(float) for r in R]; by = collections.defaultdict(list); vec = [[] for _ in R]
            for i, r in enumerate(R):
                w = list(at(r))
                for c, k, a, b in r['bumps']:
                    if own[i][w[c]] > 0: by[k].append((i, w[c], code(a), code(b)))
            for k, L in by.items():                            # у программы i: (единица, у кого ещё тот же переход)
                I, a, b = np.array([x[0] for x in L]), np.array([x[2] for x in L]), np.array([x[3] for x in L])
                for i, c, x, y in L: v = np.zeros(len(R), bool); v[I[np.maximum(a, x) < np.minimum(b, y)]] = 1; vec[i].append((c, v))
            s.own[u], s.vec[u] = own, vec
            if u == 'версии': s.by = by
    def lines(s, i, pool, rng):
        """ожидаемое число строк программы i, общих хотя бы с одним из MATES случайных спутников из pool"""
        r = s.R[i]; own = s.own['версии'][i]; D = rng.random((DRAWS, len(pool))).argpartition(MATES - 1, 1)[:, :MATES]; n = len(own); pool = np.asarray(pool)
        def joint(u):                                          # единицы с общим подъёмом версии; последний столбец - «ни в одной»
            V = np.zeros((DRAWS, len(s.own[u][i]) + 1), bool)
            for c, v in s.vec[u][i]: V[:, c] |= v[pool][D].any(1)
            return V, (V @ np.append(s.own[u][i], 0)).mean()
        V, ver = joint('версии'); N = np.zeros((DRAWS, n + 1), bool); o = dict(все=own.sum(), имена_всего=0., готово=0., имена=0., версии_или_имена=0.)
        loc = np.array([s.ids[x] for x in r['syms']], int)
        if len(loc):
            Q = s.new[np.ix_(pool, loc)]; sn = Q[D].any(1); rd = (Q | s.had[np.ix_(pool, loc)])[D].any(1); np.logical_or.at(N.T, np.array(r['first']), sn.T)
            if r['hits']:
                w = np.array([h[2] for h in r['hits']], float); at = np.array([h[0] if h[0] >= 0 else n for h in r['hits']]); cat = np.concatenate([h[1] for h in r['hits']]); off = np.cumsum([0] + [len(h[1]) for h in r['hits']])[:-1]
                gs, gr = np.logical_or.reduceat(sn[:, cat], off, 1), np.logical_or.reduceat(rd[:, cat], off, 1)
                o.update(имена_всего=w.sum(), имена=(gs @ w).mean(), готово=(gr @ w).mean(), версии_или_имена=((gs & ~V[:, at]) @ w).mean())
        a = np.append(own, 0); o['версии'] = ver; o['версии по шагам'] = joint('версии по шагам')[1]; o['версии_или_имена'] += ver; o['правки_с_именем'] = (N @ a).mean(); o['широко'] = ((V | N) @ a).mean()
        return {k: float(v) for k, v in o.items()}

KINDS = ['версии', 'версии по шагам', 'имена', 'версии_или_имена', 'правки_с_именем', 'широко', 'готово']
def sets_of(R, fam, order, purposes, live):
    """наборы одного назначения: живые программы в порядке выборки, из одной семьи - первая"""
    o = {}
    for p in purposes:
        seen, s = set(), []
        for i in order:
            if live[i] and p in R[i]['наборы'] and fam[i] not in seen: seen.add(fam[i]); s.append(i)
        if len(s) >= MIN_SET: o[p] = s
    return o

def spearman(x, y):
    rk = lambda v: (lambda o, u: np.array([(o < q).sum() + ((o == q).sum() + 1) / 2 for q in v]))(np.asarray(v), None); a, b = rk(x), rk(y)
    return float(np.corrcoef(a, b)[0, 1]) if len(a) > 2 and a.std() and b.std() else None

def common(sets, R, fam, lv, tongue, W, num, den, sh, rng, only=None):
    """общие перемены: у каждой программы семь спутников того же назначения, других назначений, того же языка. only - брать только программы этого языка"""
    if only: sets = {p: t for p, s in sets.items() if len(t := [i for i in s if tongue[i] == only]) >= MIN_SET}; lv = [i for i in lv if tongue[i] == only]
    S = list(sets.values()); mates = {(p, i): sh.lines(i, [j for j in s if j != i], rng) for p, s in sets.items() for i in s}; used = sorted({i for s in S for i in s}); rnd, lng, out = {}, {}, {}; n = len(R)
    for i in used:
        a = [j for j in lv if fam[j] != fam[i] and not set(R[j]['назначения']) & set(R[i]['назначения'])]; b = [j for j in lv if fam[j] != fam[i] and tongue[j] == tongue[i]]
        rnd[i] = sh.lines(i, a, rng) if len(a) >= MATES else None; lng[i] = sh.lines(i, b, rng) if len(b) >= MATES else None
    med = lambda x, ax=None: np.nanmedian(x, ax) if x.size and not np.isnan(x).all() else np.full(x.shape[1], np.nan) if ax == 0 else float('nan')
    for k in KINDS:
        res = {}
        for who, get in (('того же назначения', lambda p, i: mates[p, i]), ('других назначений', lambda p, i: rnd[i]), ('того же языка', lambda p, i: lng[i])):
            sel = [[i for i in s if get(p, i) is not None] for p, s in sets.items()]
            def frac(W):
                f = []
                for (p, s), t in zip(sets.items(), sel):
                    x = np.array([get(p, i)[k] for i in t]); f.append(((W[:, t] * x).sum(1), (W[:, t] * num[t]).sum(1), (W[:, t] * den[t]).sum(1)))
                with np.errstate(invalid='ignore', divide='ignore'): return np.array([a / b for a, b, c in f]), np.array([a / c for a, b, c in f])
            if not S or not all(sel): continue
            (p0, z0), (p1, z1) = frac(np.ones((1, n))), frac(W); res[who] = dict(доля=interval(float(med(p0)), med(p1, 0), False), размеров=interval(float(med(z0)), med(z1, 0), False), _p=(p0, p1))
            if who == 'того же назначения':
                u = np.array(used); m = np.array([np.mean([mates[p, i][k] for p, s in sets.items() if i in s]) for i in used]); x = m / den[u]; o = np.argsort(x, kind='stable'); res[who]['размеров_по_программам'] = interval(float(np.median(x)), wmedian(x[o], W[:, u[o]]), False); res[who]['размеров_все_вместе'] = interval(float(m.sum() / den[u].sum()), (W[:, u] @ m) / (W[:, u] @ den[u]), False)
                res['_наборы'] = {p: dict(доля=float(x), размеров=float(y)) for p, x, y in zip(sets, p0[:, 0], z0[:, 0])}
        if 'того же назначения' in res and 'других назначений' in res:
            a, b = res['того же назначения']['_p'], res['других назначений']['_p']; res['разность долей'] = interval(float(med(a[0] - b[0])), med(a[1] - b[1], 0), False)
        [x.pop('_p', None) for x in res.values() if isinstance(x, dict)]; out[k] = res
    return out, dict(наборов=len(S), программ=len(used), строк_с_новым_именем=float(np.median([sum(mates[p, i]['имена_всего'] for i in s) / max(1, num[s].sum()) for p, s in sets.items()])) if S else None)

def study(kind, All, rng, end=False):
    """весь разбор одного рода программ; end - отбор живых по концу окна"""
    All3 = [r for r in All if r.get('окно_лет', 3) == 3]; st = collections.Counter(status(r) or 'в разборе' for r in All3); R = [r for r in All3 if status(r) is None]; fam = families(R); live = [alive(r, end) for r in R]; n = len(R)
    out = dict(программ_взято=len(All), моложе_окна=len(All) - len(All3) + sum(v for t, v in st.items() if t.startswith('нет истории')), отсев=dict(st.most_common()), в_разборе=n, живых=int(sum(live)))
    bad = sum(v for t, v in st.items() if t.startswith('сбой')); out['доля_сбоев'] = bad / max(1, bad + n); off = [(r['расхождение'], r['строк_git']) for r in R if r.get('расхождение')]; out['счёты_разошлись'] = dict(программ=len(off), наибольшая_доля=max((abs(a) / max(b, 1) for a, b in off), default=0.))
    out['особые'] = dict(снятых_с_каталога=sum(bool(r.get('снята')) for r in R), с_чужой_историей=sum(bool(r.get('чужая_история')) for r in R), со_сбитыми_датами=sum(bool(r.get('сбитых_дат')) for r in R))
    pr = [pairs(r) for r in R]; purposes = sorted({p for r in R for p in r['наборы']}); sets = sets_of(R, fam, range(n), purposes, live); lv = np.flatnonzero(live)
    if not len(lv): return out, {}
    W = np.zeros((BOOT, n)); W[:, lv] = rng.multinomial(len(lv), np.full(len(lv), 1 / len(lv)), BOOT); WA = rng.multinomial(n, np.full(n, 1 / n), BOOT).astype(float); one = np.array(live, float)
    S = list(sets.values()); out['наборов'] = len(S); out['верх'] = {}; out['выпавшие_наборы'] = {p: len({fam[i] for i in range(n) if live[i] and p in R[i]['наборы']}) for p in purposes if p not in sets}
    def both(num, den, W=W, keep=one, log=True, T=S):
        num, den = np.asarray(num, float), np.asarray(den, float) * keep; a, b, t, P = summaries(num, den, T, W); return dict(по_наборам=interval(*a, log), по_программам=interval(*b, log), все_вместе=interval(*t, log)), P
    for v in VARIANTS:
        out['верх'][v], P = both([p[0][v][0] for p in pr], [p[0][v][1] for p in pr])
        if v == 'все': RP = P
    num, den = np.array([p[0]['все'][0] for p in pr]), np.array([p[0]['все'][1] for p in pr]); r = num / den
    allsets = list(sets_of(R, fam, range(n), list(sets), [True] * n).values()); out['верх']['вместе со спящими'] = both(num, den, WA, np.ones(n), T=allsets)[0]
    out['рост'] = dict(прибавка_размера=both([x['L1'].get('own', 0) - x['L0']['own'] for x in R], den, log=False)[0], убрано=both([sum(c[3] for c in x['commits']) for x in R], den)[0])
    out['порог'] = {t: {q: dict(K=[c / v[0] if v[0] else None, c / v[2] if v[2] else None], доля_общего=c / v[0] if v[0] else None, лет=3 * c / v[0] if v[0] else None) for q, v in out['верх']['все'].items()} for t, c in PRICE.items()}
    out['доли'] = {f'программ выше {t:g}': float((r[lv] > t).mean()) for t in (1, LO, HI)} | {f'наборов выше {t:g}': float((RP > t).mean()) if len(S) else None for t in (1, LO, HI)}
    out['четверти_по_программам'] = [float(x) for x in np.quantile(r[lv], [.1, .25, .5, .75, .9])]
    gone = [i for i in lv if R[i].get('снята')]; out['снятые_с_каталога'] = dict(живых_на_начало=len(gone), медиана=float(np.median(r[gone])) if gone else None, остальные=float(np.median(r[[i for i in lv if i not in set(gone)]])) if len(gone) < len(lv) else None)
    q = np.quantile(den[lv], [1 / 3, 2 / 3]); g = np.digitize(den, q); out['по_размеру'] = {t: dict(программ=int(len(k)), строк=[float(den[k].min()), float(den[k].max())], медиана=float(np.median(r[k])), вместе=float(num[k].sum() / den[k].sum())) for t, k in zip(('малые', 'средние', 'большие'), [lv[g[lv] == j] for j in range(3)]) if len(k)}
    out['по_годам'] = [dict(вместе=float(sum(pr[i][1][y][0] for i in lv) / max(1, sum(pr[i][1][y][1] for i in lv))), медиана=float(np.median([pr[i][1][y][0] / pr[i][1][y][1] for i in lv if pr[i][1][y][1] > 0])),
                            доля_строк_с_пометкой_ИИ=float(sum(pr[i][2][y][0] for i in lv) / max(1, sum(pr[i][2][y][1] for i in lv))), программ_с_пометкой_ИИ=float(np.mean([pr[i][2][y][0] > 0 for i in lv]))) for y in range(3)]
    ok = [i for i in lv if min(pr[i][1][k][1] for k in range(2)) > 0]; y1 = np.array([pr[i][1][0][0] / pr[i][1][0][1] for i in ok]); later = [(1.5 * (pr[i][1][1][0] + pr[i][1][2][0]), pr[i][1][1][1]) for i in ok]; rest = np.array([a / b for a, b in later]); fast = y1 >= np.quantile(y1, .75)
    out['быстрые'] = dict(связь_1го_и_следующих_лет=spearman(y1, rest), четверть_быстрых_дальше=dict(медиана=float(np.median(rest[fast])), вместе=float(sum(a for (a, _), f in zip(later, fast) if f) / sum(b for (_, b), f in zip(later, fast) if f)), выше_3=float((rest[fast] > LO).mean())), остальные_дальше=dict(медиана=float(np.median(rest[~fast])) if (~fast).any() else None))
    table = {p: dict(программ=len(s), верх=float(x), размер=float(den[s].sum()), добавлено=float(num[s].sum())) for (p, s), x in zip(sets.items(), RP)}
    sh = Shared(R); tongue = [max(r['langs'], key=r['langs'].get) if r['langs'] else '' for r in R]
    out['общее'], out['общее_состав'] = common(sets, R, fam, lv, tongue, W, num, den, sh, rng)
    for k, res in out['общее'].items():
        for p, x in res.pop('_наборы', {}).items(): table[p][k] = x
    if kind == 'android':                                     # имена узнаются только у Kotlin и Java: программы на других языках тянули бы разность к нулю
        out['общее_kotlin_java'], out['общее_kotlin_java_состав'] = common(sets, R, fam, lv, tongue, W, num, den, sh, rng, 'jvm'); [res.pop('_наборы', None) for res in out['общее_kotlin_java'].values()]
    low = out['общее']['версии'].get('того же назначения') or {}; none = [None] * 3
    out['правило'] = verdict(list(out['верх']['все'].values()), [low.get(q, none) for q in ('размеров', 'размеров_по_программам', 'размеров_все_вместе')], out['доля_сбоев']) if S else 'наборов нет'; out['наборы'] = dict(sorted(table.items(), key=lambda t: -t[1]['верх']))
    # самые частые общие перемены: в скольких семьях
    fams = lambda I: len({fam[i] for i in I if live[i]}); jump = {k: fams({x[0] for x in L}) for k, L in sh.by.items()}
    out['частые_подъёмы'] = [[k, v] for k, v in sorted(jump.items(), key=lambda t: (-t[1], t[0]))[:40]]; grp = collections.defaultdict(set)
    for g, name in enumerate(sh.names):
        for i in np.flatnonzero(sh.new[:, g]): grp['.'.join(name.split('.')[:3]) if kind == 'android' else name].add(i)
    out['частые_новые_имена'] = [[k, v] for k, v in sorted(((k, fams(I)) for k, I in grp.items()), key=lambda t: (-t[1], t[0]))[:60]]
    T = [dict(id=r['id'], url=r['url'], наборы=r['наборы'], живая=bool(l), размер=int(b), стало=int(r['L1'].get('own', 0)), добавлено=int(a), верх=round(float(a / b), 4), новые=int(p[0]['новые'][0]), язык=t) for r, l, a, b, p, t in zip(R, live, num, den, pr, tongue)]
    return out, T

def young(All):
    """программы моложе окна: темп с начала их собственного окна (два года или один), пересчитанный на три. Живые по построению; в главные числа не входят"""
    o = {}
    for y in (2, 1):
        R = [r for r in All if r.get('окно_лет') == y and status(r) is None]
        if not R: continue
        a, b = np.array([sum(c[1] for c in r['commits']) for r in R], float), np.array([r['L0']['own'] for r in R], float); x = 3 / y * a / b
        o[f'{y} г.'] = dict(программ=len(R), четверти=[float(q) for q in np.quantile(x, [.1, .25, .5, .75, .9])], все_вместе=float(3 / y * a.sum() / b.sum()), выше_3=float((x > LO).mean()))
    return dict(o, моложе_года=sum(str(r.get('err', '')).startswith('нет истории') for r in All))

def largest(All, top=300):
    """крупнейшие правки и крупнейшие файлы начала окна с путями: по ним отдельный читатель ищет чужой код"""
    R = [r for r in All if status(r) is None and r.get('окно_лет', 3) == 3]; C = sorted(((m, r['kind'], r['id'], i, n, p, r['L0']['own']) for r in R for i, n, p, m in r['крупные'] if p), key=lambda t: (-t[0], t[2]))[:top]; F = sorted(((n, r['kind'], r['id'], p, r['L0']['own']) for r in R for n, p in r['большие']), key=lambda t: (-t[0], t[2]))[:top]
    return dict(правки=[dict(род=k, программа=x, правка=i, строк_в_правке=n, путь=p, строк_в_файле=m, размер_программы=z) for m, k, x, i, n, p, z in C], файлы=[dict(род=k, программа=x, путь=p, строк=n, размер_программы=z) for n, k, x, p, z in F])

if __name__ == '__main__':
    O, lst, files = sys.argv[1], sys.argv[2], sys.argv[3:]; A = complete(load(files), json.load(open(lst))); rng = np.random.default_rng(SEED); res, tab = {}, {}
    for k in ('android', 'cli'):
        X = sorted((r for r in A if r['kind'] == k), key=lambda r: r['n'])
        if X: res[k], tab[k] = study(k, X, rng); res[k + ' живые к концу'], _ = study(k, X, rng, True); res[k]['молодые'] = young(X)
    J = lambda f, x, i: json.dump(x, open(os.path.join(O, f), 'w'), ensure_ascii=False, indent=i); J('summary.json', res, 1); J('programs.json', tab, 0); J('largest.json', largest(A), 0)
    print('постоянные:', dict(MIN_S=MIN_S, MAX_CLI=MAX_CLI, MIN_SET=MIN_SET, MATES=MATES, DRAWS=DRAWS, BOOT=BOOT, SEED=SEED, LO=LO, HI=HI, порог={k: round(v, 2) for k, v in PRICE.items()}))
    for k, x in res.items():
        print('=====', k, {q: x.get(q) for q in ('программ_взято', 'моложе_окна', 'в_разборе', 'живых', 'наборов', 'доля_сбоев', 'счёты_разошлись', 'особые', 'снятые_с_каталога', 'правило', 'молодые', 'выпавшие_наборы') if q in x})
        for v, y in x.get('верх', {}).items(): print(f'{v:40s}', *(f'{a}: ' + ' '.join('-' if z is None else f'{z:.2f}' for z in b) for a, b in y.items()), sep=' | ')
        for v, y in x.get('общее', {}).items(): print(f'{v:20s}', *(f"{a}: " + ' '.join('-' if z is None else f'{z:.3f}' for z in (b['доля'] if isinstance(b, dict) else b)) for a, b in y.items()), sep=' | ')
