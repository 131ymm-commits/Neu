"""JUDGE-01 («СУДЬЯ-01»): сбудутся ли на задачах CVO-01 числа судьи, снятые на складе. План — PLAN.md рядом.

  selftest              проверки на заглушках
  home  ВЫХОД           склад (SCORE-01, Haiku): прибавка заявки при отборе и доля, которая сбылась, — это и переносим
  blind ВЫХОД           CVO-01 без правды: прибавка заявки, согласие с большинством, сверка формулы с примерами
  power BLIND HOME ВЫХОД   что способен увидеть счёт: заявки настоящие, правда — заглушка с известной долей сбывшегося
  open  BLIND HOME ВЫХОД   правда, исход, описательное
  expect OPEN           исходы ожиданий плана

Выбираем из k кандидатов того, чья заявка больше (ничьи поровну, среднее по всем наборам из k). Заявка(k) и правда(k) — средние у выбранного.
  прибавка(k) = заявка(k) − заявка(1); сбылось(k) = (правда(k) − правда(1)) / прибавка(k); завышение(k) = заявка(k) − правда(k).
  Прогноз по складу: завышение(1) + (1 − сбылось на складе)·прибавка(k). Промах = завышение(k) − прогноз: сдвиг из него уходит.
"""
import itertools
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
CVO = os.path.join(ROOT, 'experiments', '2026-12-09_CVO-01')
SCORE = os.path.join(ROOT, 'experiments', '2026-10-28_SCORE-01', 'evals')
PARTS = [os.path.join(ROOT, 'gha_out', f'cvo01_test_{i}') for i in (1, 2, 3, 4)]
K, SHIFT = 6, -0.09            # сдвиг в определениях этого кода, где пустой ответ — заявка 0: 0,6309 (видно без правды) − 0,72 (docs/EVALUATOR.md)
FIRST = 1.083                  # наклон правды по заявке между задачами у первого прохода: следует из напечатанных 74/101, 0,6106, 0,0199 и 0,0564
ARMS = ('LOG', 'WIN', 'NONE')


def weights(c, k):
    """Вероятность быть выбранным у каждого кандидата: случайный набор из k, наибольшая заявка, ничьи поровну."""
    c, w, n = np.asarray(c, float), np.zeros(len(c)), 0
    for s in itertools.combinations(range(len(c)), k):
        v = c[list(s)]
        top = np.flatnonzero(v == v.max())
        for t in top:
            w[s[t]] += 1 / len(top)
        n += 1
    return w / n


def table(C):
    """Заявки задач × кандидатов → веса задач × k × кандидатов и заявка выбранного задач × k."""
    C = np.asarray(C, float)
    W = np.array([[weights(c, k) for k in range(1, C.shape[1] + 1)] for c in C])
    return W, (W * C[:, None, :]).sum(2)


def chosen(W, Y):
    return (W * np.asarray(Y, float)[:, None, :]).sum(2)


def fulfilled(claim, hit, k):
    """Сбывшаяся доля прибавки: общая по задачам (отношение средних)."""
    return float((hit[:, k - 1] - hit[:, 0]).mean() / (claim[:, k - 1] - claim[:, 0]).mean())


def miss(claim, hit, s, k):
    """Промах прогноза по складу при отборе из k: меньше нуля — выбранный завышен слабее, чем обещал склад."""
    return float(s * (claim[:, k - 1] - claim[:, 0]).mean() - (hit[:, k - 1] - hit[:, 0]).mean())


def boot_miss(claim, hit, hclaim, hhit, half, k, kh, rng, B=4000):
    """Ст. откл. промаха: задачи CVO-01 и, независимо, задачи склада внутри каждой половины."""
    lift, gain = claim[:, k - 1] - claim[:, 0], hit[:, k - 1] - hit[:, 0]
    hl, hg, half, out = hclaim[:, kh - 1] - hclaim[:, 0], hhit[:, kh - 1] - hhit[:, 0], np.asarray(half), []
    groups = [np.flatnonzero(half == g) for g in sorted(set(half.tolist()))]
    for _ in range(B):
        i = rng.integers(0, len(lift), len(lift))
        j = np.concatenate([g[rng.integers(0, len(g), len(g))] for g in groups])
        out.append(hg[j].mean() / hl[j].mean() * lift[i].mean() - gain[i].mean())
    return float(np.std(out, ddof=1))


def read(m, sd):
    """Правило чтения плана."""
    lo, hi = m - 1.96 * sd, m + 1.96 * sd
    if (lo > 0 or hi < 0) and abs(m) >= 0.05:
        return 'не переносится'
    if lo <= 0 <= hi and max(-lo, hi) < 0.10:
        return 'переносится'
    return 'не решено'


def slope(C, Y, groups=None):
    """Наклон правды по заявке внутри задачи; groups — внутри задачи ещё и внутри одинаковой метки."""
    a = b = 0.0
    for i, (c, y) in enumerate(zip(np.asarray(C, float), np.asarray(Y, float))):
        g = np.zeros(len(c)) if groups is None else np.asarray(groups[i])
        for v in set(g.tolist()):
            m = g == v
            a += float(((c[m] - c[m].mean()) * (y[m] - y[m].mean())).sum())
            b += float(((c[m] - c[m].mean()) ** 2).sum())
    return a / b if b else float('nan')


def home_data():
    claim, hit, half = [], [], []
    for stage in ('main', 'rep'):
        raw = {m: json.load(open(os.path.join(SCORE, f'{stage}_{m}.json')))['rows'] for m in ('haiku', 'opus')}
        tasks = sorted({v['task'] for v in raw['haiku'].values()} & {v['task'] for v in raw['opus'].values()})
        for t in tasks:
            c, h = [], []
            for a in ARMS:
                for j in (0, 1):
                    r = raw['haiku'][f'{t}|{a}|{j}']
                    W, cl = table([r['p']])
                    c.append(cl[0])
                    h.append(chosen(W, [r['labels']])[0])
            claim.append(np.mean(c, 0))
            hit.append(np.mean(h, 0))
            half.append(stage)
    return np.array(claim), np.array(hit), half


def cmd_home(dst):
    claim, hit, half = home_data()
    h = np.array(half)
    d = dict(tasks=len(half), claim=claim.mean(0).tolist(), hit=hit.mean(0).tolist(), fulfilled={k: fulfilled(claim, hit, k) for k in range(2, 9)},
             fulfilled_half={g: {k: fulfilled(claim[h == g], hit[h == g], k) for k in range(2, 9)} for g in ('main', 'rep')},
             per_task=dict(claim=claim.round(9).tolist(), hit=hit.round(9).tolist(), half=half))
    # сверка с напечатанным в JUDGE-00 (другой код): завышение обеих половин при k = 6 и 8
    old = json.load(open(os.path.join(ROOT, 'gha_out', 'judge00', 'curve.json')))['score']
    for g in ('main', 'rep'):
        for k in (1, 6, 8):
            a, b = float((claim - hit)[h == g, k - 1].mean()), old[f'{g}|haiku']['k'][str(k)]['self_deception']['сама'][0]
            assert abs(a - b) < 1e-4, (g, k, a, b)
    json.dump(d, open(dst, 'w'), ensure_ascii=False)
    print('склад: задач', len(half), '| сбылось при k = 4, 6, 8:', *(round(d['fulfilled'][k], 3) for k in (4, 6, 8)), '| завышение при 6:', round(d['claim'][5] - d['hit'][5], 3))


def load_cvo():
    sys.path.insert(0, CVO)
    import cvo
    return cvo


def strip(item):
    """Задача без правды: остаются номер, шаблон и открытая часть."""
    return dict(id=item['id'], T=item['T'], public=item['public'])


def head(cvo, rec, pub):
    """Ответ головы без правды: список, заявка, сходится ли формула с учебными примерами."""
    d = cvo.valid_values(rec, len(pub['queries']))
    if not d:
        return dict(values=None, claim=0.0, fit=0)
    xs, ys = [x for x, _ in pub['examples']], [y for _, y in pub['examples']]
    return dict(values=d['values'], claim=float(d['confidence']), fit=int(cvo.formula_values(d.get('formula') or '', xs) == ys), raw=d)


def cmd_blind(dst, parts=None):
    cvo, rows = load_cvo(), []
    for p in parts or PARTS:
        items = {it['id']: strip(it) for it in json.load(open(os.path.join(p, 'items.json')))['items']}
        for r in json.load(open(os.path.join(p, 'answers.json')))['answers']:
            pub, row = items[r['id']]['public'], dict(id=r['id'])
            for name, recs in (('SK', r['SK']), ('R1', [r['C']['r1'][h] for h in cvo.HEADS])):
                hs = [head(cvo, x, pub) for x in recs]
                maj = cvo.agg_point([h.get('raw') for h in hs], len(pub['queries']))
                row[name] = dict(claim=[h['claim'] for h in hs], fit=[h['fit'] for h in hs], agree=[int(bool(maj) and h['values'] == maj['values']) for h in hs],
                                 valid=[int(h['values'] is not None) for h in hs])
            rows.append(row)
    d = dict(tasks=len(rows), rows=rows)
    for name in ('SK', 'R1'):
        C = np.array([r[name]['claim'] for r in rows])
        W, cl = table(C)
        d[name] = dict(claim=cl.mean(0).tolist(), claim_range=[float(C.min()), float(C.max())], invalid=int(sum(1 - v for r in rows for v in r[name]['valid'])),
                       ties_at_top=float(np.mean([(c == c.max()).sum() > 1 for c in C])), same_claims=float(np.mean([len(set(c)) == 1 for c in C])),
                       first_claim=float(C[:, 0].mean()), **{f'over_{z}': (cl - chosen(W, [r[name][z] for r in rows])).mean(0).tolist() for z in ('agree', 'fit')})
    json.dump(d, open(dst, 'w'), ensure_ascii=False)
    for name in ('SK', 'R1'):
        x = d[name]
        print(name, 'задач', len(rows), '| заявка по k:', *(round(v, 4) for v in x['claim']), '| первый проход', round(x['first_claim'], 4), '| без ответа', x['invalid'],
              '| ничья наверху', round(x['ties_at_top'], 3), '| все заявки равны', round(x['same_claims'], 3))
        print('   завышение, если правда — согласие с большинством:', *(round(v, 3) for v in x['over_agree']), '| если правда — формула сходится с примерами:', *(round(v, 3) for v in x['over_fit']))


def forecasts(b, h):
    """Прогнозы завышения выбранного из шести, записанные до правды."""
    lift, s = b['SK']['claim'][K - 1] - b['SK']['claim'][0], h['fulfilled'][str(K)] if str(K) in h['fulfilled'] else h['fulfilled'][K]
    return {'склад': SHIFT + (1 - s) * lift, 'как на складе': h['claim'][K - 1] - h['hit'][K - 1], 'верить заявке': 0.0, 'один сдвиг': SHIFT,
            'весь отбор — шум': SHIFT + lift, 'согласие с большинством': b['SK']['over_agree'][K - 1], 'сверка с примерами': b['SK']['over_fit'][K - 1],
            'всё со склада, и сдвиг': h['claim'][0] - h['hit'][0] + (1 - s) * lift, 'наклон первого прохода': SHIFT + (1 - FIRST) * lift}


def cmd_power(blind, home, dst, worlds=400):
    b, h = json.load(open(blind)), json.load(open(home))
    C = np.array([r['SK']['claim'] for r in b['rows']])
    W, cl = table(C)
    hc, hh, half, rng, out = np.array(h['per_task']['claim']), np.array(h['per_task']['hit']), h['per_task']['half'], np.random.default_rng(20270102), {}
    sw = fulfilled(hc, hh, K)
    for s in (sw, 0.35, 0.5, 0.75, 1.0):
        P = np.clip(C.mean(1, keepdims=True) - SHIFT + s * (C - C.mean(1, keepdims=True)), 0, 1)
        r = []
        for _ in range(worlds):
            hit = chosen(W, rng.random(P.shape) < P)
            m = miss(cl, hit, sw, K)
            r.append((read(m, boot_miss(cl, hit, hc, hh, half, K, K, rng, 200)), m))
        out[f'{s:.3f}'] = dict(true_fulfilled=fulfilled(cl, chosen(W, P), K), true_miss=miss(cl, chosen(W, P), sw, K), sd=float(np.std([m for _, m in r])),
                               **{v: sum(a == v for a, _ in r) / worlds for v in ('не переносится', 'переносится', 'не решено')})
        print('доля сбывшегося %.3f:' % out[f'{s:.3f}']['true_fulfilled'], {k: round(v, 3) for k, v in out[f'{s:.3f}'].items()})
    f = forecasts(b, h)
    print('прогнозы завышения выбранного из шести:', {k: round(v, 3) for k, v in f.items()})
    json.dump(dict(worlds=out, forecasts=f), open(dst, 'w'), ensure_ascii=False, indent=1)


def truth(rows, parts=None):
    """Правда: список значений верен целиком — тем же регистрированным кодом, что в отчёте CVO-01 (cvo.judge)."""
    cvo, Y = load_cvo(), {}
    for p in parts or PARTS:
        items = {it['id']: it for it in json.load(open(os.path.join(p, 'items.json')))['items']}
        for r in json.load(open(os.path.join(p, 'answers.json')))['answers']:
            it, n = items[r['id']], len(items[r['id']]['public']['queries'])
            f = lambda x: cvo.judge(it, cvo.valid_values(x, n))['solved']  # noqa: E731
            Y[r['id']] = dict(SK=[f(x) for x in r['SK']], R1=[f(r['C']['r1'][h]) for h in cvo.HEADS])
    return {name: np.array([Y[r['id']][name] for r in rows], float) for name in ('SK', 'R1')}


def cmd_open(blind, home, dst, Y=None):
    b, h, rng = json.load(open(blind)), json.load(open(home)), np.random.default_rng(20270102)
    Y, out = Y or truth(b['rows']), {}
    hc, hh, half = np.array(h['per_task']['claim']), np.array(h['per_task']['hit']), h['per_task']['half']
    for name, kk in (('SK', 6), ('R1', 4)):
        C, y = np.array([r[name]['claim'] for r in b['rows']]), Y[name]
        W, cl = table(C)
        hit = chosen(W, y)
        s, m, over = fulfilled(hc, hh, kk), None, cl - hit
        m = miss(cl, hit, s, kk)
        sd = boot_miss(cl, hit, hc, hh, half, kk, kk, rng)
        i = rng.integers(0, len(C), (4000, len(C)))
        bands = lambda x: [float(x.mean()), float(x[i].mean(1).std(ddof=1))]  # noqa: E731
        share = [float((hit[j, kk - 1] - hit[j, 0]).mean() / (cl[j, kk - 1] - cl[j, 0]).mean()) for j in i]
        fit = [r[name]['fit'] for r in b['rows']]
        d = out[name] = dict(k=kk, home_fulfilled=s, miss=m, sd=sd, lo=m - 1.96 * sd, hi=m + 1.96 * sd, read=read(m, sd), claim=cl.mean(0).tolist(), hit=hit.mean(0).tolist(),
                             over=[bands(over[:, j]) for j in range(kk)], fulfilled={j: fulfilled(cl, hit, j) for j in range(2, kk + 1)}, fulfilled_sd=float(np.std(share, ddof=1)),
                             slope=slope(C, y), slope_same_fit=slope(C, y, fit), mixed=int(((y.mean(1) > 0) & (y.mean(1) < 1)).sum()), any_right=float(y.max(1).mean()),
                             wrong_claim=float(C[y == 0].mean()) if (y == 0).any() else None, right_claim=float(C[y == 1].mean()) if (y == 1).any() else None,
                             over_task_sd=float(over[:, kk - 1].std(ddof=1)))
        d['own16'] = d['over_task_sd'] / 4                                   # ошибка, если завышение снять с 16 своих задач с правдой
        d['own_n_005'] = math.ceil((d['over_task_sd'] / 0.05) ** 2)          # своих задач, чтобы ошибка была 0,05
        for z in ('agree', 'fit'):
            e = chosen(W, [r[name][z] for r in b['rows']])
            d[f'over_{z}'] = (cl - e).mean(0).tolist()
            d[f'error_{z}'] = [bands((hit - e)[:, j]) for j in range(kk)]      # прогноз по замене правды минус завышение
        # форма: доля сбывшегося с одной половины задач, завышение при k — на другой
        e = []
        for _ in range(400):
            q = rng.permutation(len(C))
            a, c = q[:len(q) // 2], q[len(q) // 2:]
            sa = fulfilled(cl[a], hit[a], kk)
            e.append([miss(cl[c], hit[c], sa, j) for j in range(2, kk + 1)])
        d['form_error'] = np.sqrt(np.mean(np.square(e), 0)).tolist()        # половина задач: в основном шум половин, а не форма
        gap = lambda q, z: float((hit[q, z] - hit[q, 0]).mean() - fulfilled(cl[q], hit[q], kk) * (cl[q, z] - cl[q, 0]).mean())  # noqa: E731
        d['form_gap'] = [[gap(slice(None), z), float(np.std([gap(q, z) for q in i], ddof=1))] for z in range(1, kk - 1)]      # форма: правда(k) минус ожидаемая по доле при наибольшем k
    y, C, V = Y['SK'], *(np.array([r['SK'][z] for r in b['rows']]) for z in ('claim', 'valid'))
    out['check'] = dict(first_solved=int(y[:, 0].sum()), first_claim=float(C[:, 0].mean()), all_claim=float(np.mean([c[v == 1].mean() if v.any() else 0.0 for c, v in zip(C, V)])), all_claim_empty_zero=float(C.mean()), all_solved=float(y.mean()),
                        first_over=float(np.maximum(0, C[:, 0] - y[:, 0]).mean()), first_brier=float(((C[:, 0] - y[:, 0]) ** 2).mean()))
    f, o = forecasts(b, h), out['SK']['over'][K - 1][0]
    out['forecasts'] = {k: dict(said=v, error=v - o) for k, v in f.items()}
    json.dump(out, open(dst, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


def cmd_expect(path):
    d = json.load(open(path))
    s, r, c, f = d['SK'], d['R1'], d['check'], {k: v['error'] for k, v in d['forecasts'].items()}
    lift = s['claim'][5] - s['claim'][0]
    rows = [('Е1', c['first_solved'] == 74 and abs(c['first_claim'] - .6106) < 1e-4 and abs(c['all_claim'] - .6364) < 1e-4 and abs(c['first_over'] - .0199) < 1e-4 and abs(c['first_brier'] - .0564) < 1e-4),
            ('Е2', .10 <= lift <= .30), ('Е3', s['fulfilled'][str(K)] > .5), ('Е4', s['read'] == 'не переносится'), ('Е5', s['miss'] < 0), ('Е6', s['over'][5][0] < 0),
            ('Е7', abs(f['как на складе']) > .10), ('Е8', abs(f['согласие с большинством']) <= .05), ('Е9', abs(f['согласие с большинством']) < abs(f['склад'])),
            ('Е10', r['fulfilled']['4'] > .5), ('Е11', s['own16'] < abs(s['miss'])), ('Е12', s['slope_same_fit'] < s['slope'] / 2), ('Е13', max(s['form_error']) <= .05)]
    for n, v in rows:
        print(n, 'сбылось' if v else 'НЕ сбылось')
    return 0


# ───────────────────────── заглушки ─────────────────────────
def selftest():
    rng, bad = np.random.default_rng(1), []

    def ok(name, cond, info=''):
        print('да ' if cond else 'НЕТ', name, info)
        if not cond:
            bad.append(name)
    # веса: точная формула порядковых статистик без ничьих, ничьи поровну, один кандидат
    c = rng.random(6)
    o = np.argsort(c)
    ok('веса = порядковые статистики', all(abs(weights(c, k)[o[r]] - (math.comb(r, k - 1) / math.comb(6, k) if r >= k - 1 else 0)) < 1e-12 for k in range(1, 7) for r in range(6)))
    ok('ничья поровну', np.allclose(weights([.9, .9, .1], 3), [.5, .5, 0]) and np.allclose(weights([.5, .5, .5], 1), [1 / 3] * 3))
    # миры с известной долей сбывшегося
    n = 6000
    C = .6 + .15 * rng.standard_normal((n, 6))
    W, cl = table(C[:2000])
    for s in (0.0, 0.3, 1.0):
        Y = .68 + s * (C - .6) + .1 * rng.standard_normal(C.shape)
        hit = chosen(W, Y[:2000])
        ok(f'доля сбывшегося {s}', abs(fulfilled(cl, hit, 6) - s) < .03 and abs(slope(C, Y) - s) < .01, f'{fulfilled(cl, hit, 6):.3f}, наклон {slope(C, Y):.3f}')
        ok(f'завышение при {s} = сдвиг + (1 − s)·прибавка', abs((cl - hit)[:, 5].mean() - (-.08 + (1 - s) * (cl[:, 5] - cl[:, 0]).mean())) < .01)
        ok(f'промах при {s} и складе 0,3', abs(miss(cl, hit, .3, 6) - (.3 - s) * (cl[:, 5] - cl[:, 0]).mean()) < .006)
    ok('наклон внутри метки: метка несёт всё', abs(slope([[.1, .2, .8, .9]] * 3, [[0, 0, 1, 1]] * 3, [[0, 0, 1, 1]] * 3)) < 1e-12 and slope([[.1, .2, .8, .9]], [[0, 0, 1, 1]]) > 1)
    # разброс бутстрепа против разброса повторов мира
    hc, hh = cl[1000:1200], chosen(W[1000:1200], .5 + .15 * (C[1000:1200] - .6) + .4 * rng.standard_normal((200, 6)))
    ms, sds = [], []
    for t in range(60):
        j = rng.integers(0, 1000, 100)
        y = (rng.random((100, 6)) < np.clip(.68 + .5 * (C[j] - .6), 0, 1)).astype(float)
        ht = chosen(W[j], y)
        ms.append(miss(cl[j], ht, fulfilled(hc, hh, 6), 6))
        if t < 12:
            sds.append(boot_miss(cl[j], ht, np.repeat(hc[:, :], 50, 0), np.repeat(hh, 50, 0), ['a'] * 10000, 6, 6, rng, 200))
    ok('ст. откл. бутстрепа близко к разбросу повторов', .75 < np.mean(sds) / np.std(ms, ddof=1) < 1.35, f'{np.mean(sds):.4f} против {np.std(ms, ddof=1):.4f}')
    ok('правило чтения', [read(-.15, .03), read(.01, .03), read(.03, .05), read(-.04, .01), read(.09, .02), read(0, .06)] == ['не переносится', 'переносится', 'не решено', 'не решено', 'не переносится', 'не решено'])
    print('не прошло:', len(bad))
    return 1 if bad else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    sys.exit({'selftest': selftest, 'home': cmd_home, 'blind': cmd_blind, 'power': cmd_power, 'open': cmd_open, 'expect': cmd_expect}[a[0]](*a[1:]) or 0)
