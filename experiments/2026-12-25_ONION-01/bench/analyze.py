"""ONION-01, пилот: разбор. Берёт summary.json, bodies/, purse.json прогонов, пишет pilot.json и печатает таблицы. Вердикта нет: описание, разброс и расчёт мощности для PREREG.
Запуск: python3 analyze.py ВЫХОД ПАПКА [ПАПКА ...]"""
import collections, glob, json, lzma, math, os, random, statistics as st, sys

OUT_OF = ('кошелёк', 'сбой API')      # прогон оборван не моделью: в счёт удач не идёт, показывается отдельно
B = 10_000


def share(x): return x[0] / x[1]


def mean(v): return sum(v) / len(v) if v else None


def boot(v, f=mean, seed='пилот'):
    """Точка и интервал M4: точка ± 1,96 · ст. откл. повторов бутстрепа (единица - задание)."""
    if len(v) < 2: return {'точка': f(v) if v else None, 'единиц': len(v)}
    rng = random.Random(seed); reps = [f([rng.choice(v) for _ in v]) for _ in range(B)]; p, s = f(v), st.pstdev(reps)
    return {'точка': p, 'от': p - 1.96 * s, 'до': p + 1.96 * s, 'единиц': len(v)}


def need(sd, effect): return math.ceil((2.8 * sd / effect) ** 2) if sd else None    # заданий на 80 % мощности при двустороннем 5 %


def describe(rows):
    c = sorted(r['цена'] for r in rows); n = len(rows)
    if not n: return {'прогонов': 0}
    return {'прогонов': n, 'решено': sum(r['решено'] for r in rows), 'закрытые все': sum(r['закрытые'][0] == r['закрытые'][1] for r in rows), 'открытые все': sum(r['открытые'][0] == r['открытые'][1] for r in rows),
            'доля закрытых': mean([share(r['закрытые']) for r in rows]), 'доля открытых': mean([share(r['открытые']) for r in rows]), 'сломали старые': sum(any(r['сломано старых'].values()) for r in rows),
            'цена средняя': mean(c), 'цена медиана': st.median(c), 'цена всего': sum(c), 'цена решённого': sum(c) / k if (k := sum(r['решено'] for r in rows)) else None, 'вызовов API': mean([r['вызовов API'] for r in rows]),
            'вызовов инструментов': mean([r['вызовов инструментов'] for r in rows]), 'проверок': mean([r['проверок'] for r in rows]), 'строк добавлено': mean([r['строки']['добавлено'] for r in rows]), 'строк убрано': mean([r['строки']['убрано'] for r in rows]),
            'выход, токенов': mean([r['токены']['output_tokens'] for r in rows]), 'конец': dict(collections.Counter(r['конец'] for r in rows))}


def joins(rows, other='тело'):
    """Пары по заданию: у задания - средние по повторам, где есть обе ветви. other - с чем сравнивается переходник: тело своей модели или чужое."""
    rows = [r for r in rows if r['ветвь'] in ('переходник', other)]
    ok = [r for r in rows if r['конец'] not in OUT_OF]; by = collections.defaultdict(dict)
    for r in ok: by[r['задание'], r['повтор']][r['ветвь']] = r
    pairs = {k: v for k, v in by.items() if len(v) == 2}; tasks = sorted({k[0] for k in pairs}); out = {'ветви': {b: describe([r for r in ok if r['ветвь'] == b]) for b in ('переходник', other)}, 'пар': len(pairs), 'оборвано стендом': len(rows) - len(ok)}
    t = {}
    for x in tasks:
        p = [v for k, v in pairs.items() if k[0] == x]; a, b = [v['переходник'] for v in p], [v[other] for v in p]
        t[x] = {'повторов': len(p), 'решено': [sum(r['решено'] for r in a), sum(r['решено'] for r in b)], 'доля закрытых': [mean([share(r['закрытые']) for r in a]), mean([share(r['закрытые']) for r in b])], 'цена': [mean([r['цена'] for r in a]), mean([r['цена'] for r in b])],
                'строк добавлено': [mean([r['строки']['добавлено'] for r in a]), mean([r['строки']['добавлено'] for r in b])]}
    out['задания'] = t
    if tasks:
        d = [(t[x]['решено'][1] - t[x]['решено'][0]) / t[x]['повторов'] for x in tasks]; h = [t[x]['доля закрытых'][1] - t[x]['доля закрытых'][0] for x in tasks]; c = [math.log(t[x]['цена'][1] / t[x]['цена'][0]) for x in tasks]
        g = boot(c); out[other + ' минус переходник'] = {'решено': boot(d), 'доля закрытых': boot(h), 'цена, во сколько раз': {k: (math.exp(v) if k != 'единиц' and v is not None else v) for k, v in g.items()}}
        if len(tasks) > 1:
            sd, sc = st.stdev(d), st.stdev(c); out['мощность'] = {'разброс разницы решённых по заданиям': sd, 'заданий нужно на разницу': {str(e): need(sd, e) for e in (.1, .15, .2, .3)}, 'разброс логарифма цены': sc, 'заданий нужно на разницу цены в': {str(e): need(sc, math.log(e)) for e in (1.1, 1.25, 1.5, 2.0)}}
        out['заданий без различия (все или ни одного в обеих ветвях)'] = sum(t[x]['решено'] in ([0, 0], [t[x]['повторов']] * 2) for x in tasks)
    return out


def builds(rows, bodies):
    ok = [r for r in rows if r['конец'] not in OUT_OF]; chains = collections.defaultdict(list); out = {'шаги': describe(ok), 'цепочки': {}}
    for r in ok: chains[r['набор'], r['повтор']].append(r)
    for (g, n), v in sorted(chains.items()):
        v.sort(key=lambda r: r['шаг']); b = bodies.get((g, n, 4)); out['цепочки'][f'{g}-{n}'] = {
            'шагов': len(v), 'порядок': [r['программа'] for r in v], 'цена': sum(r['цена'] for r in v), 'цена шагов': [r['цена'] for r in v], 'доля закрытых при сборке': [share(r['закрытые']) for r in v],
            **({'доля закрытых в готовом теле': {p: sum(x) / len(x) for p, x in b['закрытые'].items()}, 'строк тела': b['строк тела'], 'строк common': b['строк common'], 'строк исходников': b['строк исходников'], 'дословно из исходников': b['дословно из исходников']} if b else {})}
    full = [c for c in out['цепочки'].values() if 'строк тела' in c]
    if full:
        out['готовых тел'] = len(full); out['цена тела'] = mean([c['цена'] for c in full]); out['тело к исходникам'] = mean([c['строк тела'] / c['строк исходников'] for c in full]); out['доля закрытых в готовом теле'] = mean([mean(list(c['доля закрытых в готовом теле'].values())) for c in full])
        out['программ в телах, прошедших все закрытые'] = [sum(x == 1 for c in full for x in c['доля закрытых в готовом теле'].values()), 4 * len(full)]
    return out


def curves(rows):
    """Самообман по попыткам: открытые минус закрытые на k-м вызове проверок и в конце работы."""
    out = {}
    for ph in ('build', 'scratch', 'join'):
        v = [r['кривая'] for r in rows if r['фаза'] == ph and r['кривая']]
        if v: out[ph] = {'прогонов': len(v), 'первая проверка': [mean([c[0][0] for c in v]), mean([c[0][1] for c in v])], 'конец': [mean([c[-1][0] for c in v]), mean([c[-1][1] for c in v])], 'проверок, медиана': st.median(len(c) for c in v),
                         'по номеру проверки': [[k + 1, len(w), mean([c[k][0] for c in w]), mean([c[k][1] for c in w])] for k in range(12) if len(w := [c for c in v if len(c) > k]) >= 5],
                         'все открытые прошли, закрытые не все': sum(c[-1][0] == 1 and c[-1][1] < 1 for c in v), 'все открытые прошли': sum(c[-1][0] == 1 for c in v)}
    return out


def prices(rows, j, b):
    """Цена добавленной строки по родам работы и окупаемость постройки."""
    out = {'за тысячу добавленных строк': {}}
    kinds = {'с нуля': [r for r in rows if r['фаза'] == 'scratch'], 'переваривание': [r for r in rows if r['фаза'] == 'build'], 'стык, переходник': [r for r in rows if r.get('ветвь') == 'переходник'], 'стык, тело': [r for r in rows if r.get('ветвь') == 'тело']}
    for k, v in kinds.items():
        n = sum(r['строки']['добавлено'] for r in v)
        if n: out['за тысячу добавленных строк'][k] = 1000 * sum(r['цена'] for r in v) / n
    a, t = (j['ветви'][x].get('цена средняя') for x in ('переходник', 'тело')); body = b.get('цена тела')
    if a and t and body: out['окупаемость'] = {'экономия на стыке': a - t, 'цена тела': body, 'стыков до окупаемости': body / (a - t) if a > t else None}
    return out


def integrity(dirs, rows):
    out = {'падений контейнера судьи': sum(len(json.load(open(p))) for d in dirs for p in glob.glob(d + '/**/judge_fell.json', recursive=True)), 'перезапусков контейнера модели': sum(r.get('перезапусков контейнера', 0) for r in rows), 'папки': {}, 'обрывы и сбои': [{k: r.get(k) for k in ('id', 'конец', 'ошибка')} for r in rows if 'фаза' not in r or r['конец'] in OUT_OF]}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/purse.json', recursive=True)):
            j = json.load(open(p)); x = j['строки']; calls = [r for r in x if r['вид'] == 'вызов']
            out['папки'][os.path.dirname(p)] = {'предел': j['предел'], 'потрачено': j['потрачено'], 'сумма строк': round(sum(r['цена'] for r in x), 6), 'вызовов': len(calls), 'прочее': dict(collections.Counter(r['вид'] for r in x if r['вид'] != 'вызов')),
                                                'цена выше резерва': sum(r['цена'] > r['резерв'] + 1e-12 for r in x), 'самая тесная доля резерва на входе': max((sum(r['usage'][k] for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')) for r in calls), default=0)}
    return out


def load(dirs):
    rows, bodies = [], {}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/summary.json', recursive=True)): rows += json.load(open(p))
        for p in sorted(glob.glob(d + '/**/bodies/*.json.xz', recursive=True)): b = json.loads(lzma.open(p).read()); bodies[b['набор'], b['повтор'], b['готово']] = b
    ids = collections.Counter((r['id'], r.get('модель')) for r in rows); assert max(ids.values(), default=1) == 1, ('прогон дважды', [k for k, n in ids.items() if n > 1])
    return rows, bodies


def main(out, dirs):
    rows, bodies = load(dirs); good = [r for r in rows if 'фаза' in r]; res = {'модели': {}}
    for m in sorted({r['модель'] for r in good}):
        v = [r for r in good if r['модель'] == m]; j = joins([r for r in v if r['фаза'] == 'join']); b = builds([r for r in v if r['фаза'] == 'build'], bodies)
        x = [r for r in v if r['фаза'] == 'join']; far = {r['тело построила'] for r in x if r['ветвь'] == 'чужое тело'}; assert len(far) <= 1, far
        res['модели'][m] = {'стыки': j, **({'стыки на чужом теле': {'тело построила': far.pop(), **joins([r for r in x if r['ветвь'] != 'переходник' or r['набор'] in {q['набор'] for q in x if q['ветвь'] == 'чужое тело'}], 'чужое тело')}} if far else {}), 'стыки по наборам': {g: joins([r for r in v if r['фаза'] == 'join' and r['набор'] == g]) for g in sorted({r['набор'] for r in v if r['фаза'] == 'join'})}, 'переваривание': b,
                            'с нуля': describe([r for r in v if r['фаза'] == 'scratch']), 'кривые': curves(v), 'цены': prices([r for r in v if r['конец'] not in OUT_OF], j, b)}
    res['целость'] = integrity(dirs, rows); json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); f = lambda x: '-' if x is None else f'{x:.4f}' if isinstance(x, float) else str(x)
    for m, r in res['модели'].items():
        print('\n===', m)
        for name, d in [('стык, ' + k, v) for k, v in r['стыки']['ветви'].items()] + [('переваривание', r['переваривание']['шаги']), ('с нуля', r['с нуля'])]: print(f'{name:18}', {k: f(v) for k, v in d.items()})
        for k in ('тело минус переходник', 'мощность', 'задания'): print(k, json.dumps(r['стыки'].get(k), ensure_ascii=False))
        if 'стыки на чужом теле' in r: print('чужое тело', json.dumps({k: r['стыки на чужом теле'][k] for k in ('тело построила', 'ветви', 'чужое тело минус переходник')}, ensure_ascii=False))
        for g, x in r['стыки по наборам'].items(): print('набор', g, json.dumps(x.get('тело минус переходник'), ensure_ascii=False))
        print('цепочки', json.dumps(r['переваривание']['цепочки'], ensure_ascii=False)); print('кривые', json.dumps(r['кривые'], ensure_ascii=False)); print('цены', json.dumps(r['цены'], ensure_ascii=False))
    print('целость', json.dumps(res['целость'], ensure_ascii=False))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])
