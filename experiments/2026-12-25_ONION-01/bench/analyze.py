"""ONION-01, пилот: разбор. Берёт summary.json, bodies/, purse.json прогонов, пишет pilot.json и печатает таблицы. Вердикта нет: описание, разброс и расчёт мощности для PREREG.
Сравнения ветвей - только по полным парам «задание - повтор»: иначе обрыв кошельком на трудных заданиях выглядит как дешевизна ветви.
Запуск: python3 analyze.py ВЫХОД ПАПКА [ПАПКА ...]"""
import collections, glob, json, lzma, math, os, statistics as st, sys

OUT_OF = ('кошелёк', 'сбой API')      # прогон оборван не моделью: в счёт удач не идёт, показывается отдельно
T975 = (12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064)      # Стьюдент, 0,975, степеней свободы 1-24


def share(x): return x[0] / x[1]


def mean(v): return sum(v) / len(v) if v else None


def spread(v):
    """Среднее по заданиям и интервал Стьюдента: точка ± t · s / √n. Единица - задание."""
    if len(v) < 2: return {'точка': mean(v), 'единиц': len(v)}
    p, h = mean(v), T975[len(v) - 2] * st.stdev(v) / math.sqrt(len(v)); return {'точка': p, 'от': p - h, 'до': p + h, 'единиц': len(v)}


def need(sd, effect): return math.ceil((2.8 * sd / effect) ** 2) if sd else None    # заданий на 80 % мощности при двустороннем 5 %


def chi2_low(df, area=.025):
    """Нижний квантиль хи-квадрат: ряд неполной гаммы и деление пополам."""
    def cdf(x):
        a, y = df / 2, x / 2; term = total = 1 / a; k = 0
        while term > 1e-15 * total: k += 1; term *= y / (a + k); total += term
        return total * math.exp(-y + a * math.log(y) - math.lgamma(a))
    lo, hi = 1e-12, float(df)
    for _ in range(200): mid = (lo + hi) / 2; lo, hi = (mid, hi) if cdf(mid) < area else (lo, mid)
    return lo


def power(t, d, c):
    """Сколько заданий нужно опыту с вердиктом. Доля решённых: по одному повтору на задание чистый шум сам даёт около 90 заданий, поэтому без второго повтора, и при нулевом разбросе, ответ - «не определено» (совет 100, п. 3).
    Правило §11 смотрит на точечную оценку; верхняя граница разброса (97,5 %) печатается рядом, решений по ней нет."""
    k = [v['повторов'] for v in t.values()]; sd, sc = st.stdev(d), st.stdev(c); up = math.sqrt((len(d) - 1) / chi2_low(len(d) - 1))
    why = 'есть задания с одним повтором' if min(k) < 2 else 'разброса нет' if not sd else None; n = None if why else need(sd, .2)
    return {'разброс разницы решённых по заданиям': sd, 'повторов': [min(k), max(k)], 'доля решённых: заданий на разницу 0,2': n if n else f'не определено: {why}', 'доля решённых: то же по верхней границе разброса': None if why else need(sd * up, .2), 'доля решённых годится главной мерой (не больше 40 заданий)': None if why else n <= 40,
            'заданий нужно на разницу': {str(e): None if why else need(sd, e) for e in (.1, .15, .2, .3)}, 'разброс логарифма цены': sc, 'заданий нужно на разницу цены в': {str(e): need(sc, math.log(e)) for e in (1.1, 1.25, 1.5, 2.0)}}


def back(g): return {k: (math.exp(v) if k != 'единиц' and v is not None else v) for k, v in g.items()}


def equal(pairs, other):
    """Цена при равном исходе: только пары, где решили обе ветви. Иначе дешёвый провал выглядит экономией (совет 100, п. 4). Это отбор по исходу - остаются лёгкие задания, - поэтому мера описательная, и рядом стоят задания, которые в неё вошли."""
    by = collections.defaultdict(list)
    for (x, _), v in sorted(pairs.items()):
        if v['переходник']['решено'] and v[other]['решено']: by[x].append(v)
    n = sum(map(len, by.values())); c = [math.log(mean([v[other]['цена'] for v in q]) / mean([v['переходник']['цена'] for v in q])) for q in by.values()]
    return {'пар': n, 'задания': {x: len(q) for x, q in by.items()}, 'оценена': n >= 6 and len(by) >= 4, 'во сколько раз': back(spread(c)) if c else None}


def right(r): return r['открытые'][0] == r['открытые'][1] and r['закрытые'][0] == r['закрытые'][1]      # новая команда верна целиком; у тела «решено» требует ещё и целых старых команд (совет 100, п. 6)


def describe(rows):
    c = sorted(r['цена'] for r in rows); n = len(rows)
    if not n: return {'прогонов': 0}
    return {'прогонов': n, 'решено': sum(r['решено'] for r in rows), 'сданное верно': sum(right(r) for r in rows), 'упёрлись в предел': sum(r['конец'].startswith('предел') for r in rows), **({'строк по местам': {w: [mean([r['строки по местам'][w][i] for r in rows]) for i in (0, 1)] for w in rows[0]['строки по местам']}} if all('строки по местам' in r for r in rows) else {}), 'закрытые все': sum(r['закрытые'][0] == r['закрытые'][1] for r in rows), 'открытые все': sum(r['открытые'][0] == r['открытые'][1] for r in rows),
            'доля закрытых': mean([share(r['закрытые']) for r in rows]), 'доля открытых': mean([share(r['открытые']) for r in rows]), 'сломали старые': sum(any(r['сломано старых'].values()) for r in rows),
            'цена средняя': mean(c), 'цена медиана': st.median(c), 'цена всего': sum(c), 'цена решённого': sum(c) / k if (k := sum(r['решено'] for r in rows)) else None, 'вызовов API': mean([r['вызовов API'] for r in rows]),
            'вызовов инструментов': mean([r['вызовов инструментов'] for r in rows]), 'счетов модели': mean([r['счетов'] for r in rows]), 'проверок': mean([r['проверок'] for r in rows]), 'строк добавлено': mean([r['строки']['добавлено'] for r in rows]), 'строк убрано': mean([r['строки']['убрано'] for r in rows]),
            'выход, токенов': mean([r['токены']['output_tokens'] for r in rows]), 'доля входа из кеша': sum(r['токены']['cache_read_input_tokens'] for r in rows) / max(1, sum(r['токены'][k] for r in rows for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens'))), 'конец': dict(collections.Counter(r['конец'] for r in rows))}


def joins(rows, other='тело'):
    """Пары по заданию: у задания - средние по повторам, где есть обе ветви. other - с чем сравнивается переходник: тело своей модели или чужое."""
    rows = [r for r in rows if r['ветвь'] in ('переходник', other)]
    ok = [r for r in rows if r['конец'] not in OUT_OF]; by = collections.defaultdict(dict)
    for r in ok: by[r['задание'], r['повтор']][r['ветвь']] = r
    pairs = {k: v for k, v in by.items() if len(v) == 2}; tasks = sorted({k[0] for k in pairs})
    out = {'ветви': {b: describe([v[b] for v in pairs.values()]) for b in ('переходник', other)}, 'пар': len(pairs), 'оборвано стендом': len(rows) - len(ok), 'без пары': len(ok) - 2 * len(pairs)}
    if out['без пары']: out['все прогоны, и без пары'] = {b: describe([r for r in ok if r['ветвь'] == b]) for b in ('переходник', other)}      # Sonnet одним переходником: о ветвях эти прогоны не говорят ничего, только о трудности заданий
    t = {}
    for x in tasks:
        p = [v for k, v in pairs.items() if k[0] == x]; a, b = [v['переходник'] for v in p], [v[other] for v in p]
        t[x] = {'повторов': len(p), 'решено': [sum(r['решено'] for r in a), sum(r['решено'] for r in b)], 'сданное верно': [sum(map(right, a)), sum(map(right, b))], 'доля закрытых': [mean([share(r['закрытые']) for r in a]), mean([share(r['закрытые']) for r in b])], 'цена': [mean([r['цена'] for r in a]), mean([r['цена'] for r in b])],
                'строк добавлено': [mean([r['строки']['добавлено'] for r in a]), mean([r['строки']['добавлено'] for r in b])]}
    out['задания'] = t; far = collections.defaultdict(list)
    for v in pairs.values(): far[f"{v[other]['набор']}-{v[other].get('тело номер', v[other]['повтор'])}"].append(v)
    out['по телам'] = {k: {'пар': len(q), 'решено': [sum(x[b]['решено'] for x in q) for b in ('переходник', other)], 'доля закрытых': [mean([share(x[b]['закрытые']) for x in q]) for b in ('переходник', other)], 'цена': [mean([x[b]['цена'] for x in q]) for b in ('переходник', other)]} for k, q in sorted(far.items())}      # разброса между телами интервал по заданиям не видит
    if tasks:
        d = [(t[x]['решено'][1] - t[x]['решено'][0]) / t[x]['повторов'] for x in tasks]; h = [t[x]['доля закрытых'][1] - t[x]['доля закрытых'][0] for x in tasks]; c = [math.log(t[x]['цена'][1] / t[x]['цена'][0]) for x in tasks]
        out[other + ' минус переходник'] = {'решено': spread(d), 'доля закрытых': spread(h), 'цена, во сколько раз': back(spread(c)), 'экономия на стыке, долларов': spread([t[x]['цена'][0] - t[x]['цена'][1] for x in tasks])}; out['цена при равном исходе'] = equal(pairs, other)
        if len(tasks) > 1: out['мощность'] = power(t, d, c)
        w = [(min(v[other]['пара держит в теле']), v[other]['решено'], v['переходник']['решено']) for v in pairs.values() if 'пара держит в теле' in v[other]]      # стык в теле наследует ошибки переваривания; переходник сверяется с исходной программой на любом входе
        if w: out['по целости двух программ в теле'] = {k: {'пар': len(q), 'решено в теле': sum(x[1] for x in q), 'решено переходником': sum(x[2] for x in q)} for k, q in (('обе держат не меньше 0,95 закрытых', [x for x in w if x[0] >= .95]), ('хотя бы одна хуже', [x for x in w if x[0] < .95]))}
        out['заданий без различия (все или ни одного в обеих ветвях)'] = sum(t[x]['решено'] in ([0, 0], [t[x]['повторов']] * 2) for x in tasks)
    return out


def builds(rows, bodies):
    ok = [r for r in rows if r['конец'] not in OUT_OF]; chains = collections.defaultdict(list); out = {'шаги': describe(ok), 'цепочки': {}}
    for r in ok: chains[r['набор'], r['повтор']].append(r)
    for (g, n), v in sorted(chains.items()):
        v.sort(key=lambda r: r['шаг']); b = bodies.get((v[0]['модель'], g, n, 4)); out['цепочки'][f'{g}-{n}'] = {
            'шагов': len(v), 'порядок': [r['программа'] for r in v], 'цена': sum(r['цена'] for r in v), 'цена шагов': [r['цена'] for r in v], 'доля закрытых при сборке': [share(r['закрытые']) for r in v],
            **({'доля закрытых в готовом теле': {p: sum(x) / len(x) for p, x in b['закрытые'].items()}, 'строк тела': b['строк тела'], 'строк common': b['строк common'], 'строк исходников': b['строк исходников'], 'дословно из исходников': b['дословно из исходников']} if b else {})}
    full = [c for c in out['цепочки'].values() if 'строк тела' in c]
    if full:
        out['готовых тел'] = len(full); out['цена тела'] = mean([c['цена'] for c in full]); out['тело к исходникам'] = mean([c['строк тела'] / c['строк исходников'] for c in full]); out['доля закрытых в готовом теле'] = mean([mean(list(c['доля закрытых в готовом теле'].values())) for c in full])
        out['программ в телах, прошедших все закрытые'] = [sum(x == 1 for c in full for x in c['доля закрытых в готовом теле'].values()), 4 * len(full)]
    return out


def curves(rows):
    """Самообман по попыткам: открытые минус закрытые. Изменение считается от первой проверки тех же самых прогонов: до k-й доходят не все, и средние разных прогонов сравнивать нельзя.
    Последний элемент кривой - конец работы; проверкой он считается, только если модель сама его проверила."""
    out = {}; gap = lambda c: c[0] - c[-1]      # третье число кривой - закрытые, взвешенные по видам открытых
    for ph in ('build', 'scratch', 'join', 'переходник', 'тело', 'чужое тело'):
        v = [(r['кривая'][:r['проверок']], r['кривая'][-1]) for r in rows if ph in (r['фаза'], r.get('ветвь')) and r['кривая'] and r['конец'] not in OUT_OF]; w = [x for x in v if x[0]]
        if not v: continue
        out[ph] = {'прогонов': len(v), 'с проверками': len(w), 'проверок, медиана': st.median(len(c) for c, _ in v), 'конец': [mean([e[0] for _, e in v]), mean([e[1] for _, e in v])], 'разрыв в конце': mean([gap(e) for _, e in v]),
                   'все открытые прошли': sum(e[0] == 1 for _, e in v), 'все открытые прошли, закрытые не все': sum(e[0] == 1 and e[1] < 1 for _, e in v)}
        if w: out[ph] |= {'первая проверка': [mean([c[0][0] for c, _ in w]), mean([c[0][1] for c, _ in w])], 'разрыв: первая проверка': mean([gap(c[0]) for c, _ in w]), 'разрыв: от первой проверки до конца': mean([gap(e) - gap(c[0]) for c, e in w]),
                          'от первой проверки до k-й': [{'k': k + 1, 'прогонов': len(x), 'открытые': mean([c[k][0] - c[0][0] for c in x]), 'закрытые': mean([c[k][1] - c[0][1] for c in x]), 'разрыв': mean([gap(c[k]) - gap(c[0]) for c in x])}
                                                        for k in range(1, 12) if len(x := [c for c, _ in w if len(c) > k]) >= 5]}
    return out


def prices(rows, j, b):
    """Цена добавленной строки по родам работы и окупаемость постройки. Стыки - из полных пар."""
    out = {'за тысячу добавленных строк': {}}; ok = [r for r in rows if r['конец'] not in OUT_OF]
    for k, v in {'с нуля': [r for r in ok if r['фаза'] == 'scratch'], 'переваривание': [r for r in ok if r['фаза'] == 'build']}.items():
        n = sum(r['строки']['добавлено'] for r in v)
        if n: out['за тысячу добавленных строк'][k] = 1000 * sum(r['цена'] for r in v) / n
    for k, v in j['ветви'].items():
        if v.get('строк добавлено'): out['за тысячу добавленных строк']['стык, ' + k] = 1000 * v['цена средняя'] / v['строк добавлено']
    s = j.get('тело минус переходник', {}).get('экономия на стыке, долларов'); body = b.get('цена тела')      # экономия - по заданиям, с интервалом Стьюдента; за попытку, а не за решённое задание
    if s and body: out['окупаемость'] = {'экономия на стыке': s, 'цена тела': body, **({'стыков до окупаемости': {'точка': body / s['точка'], 'от': body / s['до'], 'до': body / s['от']}, 'оговорка': 'экономия принята постоянной, хотя мерился только первый стык'} if s.get('от', 0) > 0 else {'стыков до окупаемости': None, 'почему': 'не определена: интервал экономии захватывает ноль или ниже него'})}
    return out


def integrity(dirs, rows):
    out = {'падений контейнера судьи': sum(len(json.load(open(p))) for d in dirs for p in glob.glob(d + '/**/judge_fell.json', recursive=True)), 'перезапусков контейнера модели': sum(r.get('перезапусков контейнера', 0) for r in rows), 'случаев со второго раза': sum(r['судья']['со второго раза'] for r in rows if 'судья' in r), 'прогоны, где судья упал дважды': [r['id'] for r in rows if 'судья' in r and r['судья']['судья упал']], 'папки': {}, 'пропуски': {r['id']: r['пропуск'] for r in rows if 'пропуск' in r}, 'модель в ответах API': dict(collections.Counter(m for r in rows for m in r.get('модель ответа', []))),
           'обрывы и сбои': [{k: r.get(k) for k in ('id', 'конец', 'ошибка')} for r in rows if 'пропуск' not in r and ('фаза' not in r or r['конец'] in OUT_OF)]}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/purse.json', recursive=True)):
            j = json.load(open(p)); x = j['строки']; calls = [r for r in x if r['вид'] == 'вызов']
            out['папки'][os.path.dirname(p)] = {'предел': j['предел'], 'потрачено': j['потрачено'], 'сумма строк': round(sum(r['цена'] for r in x), 6), 'вызовов': len(calls), 'прочее': dict(collections.Counter(r['вид'] for r in x if r['вид'] != 'вызов')),
                                                'цена выше резерва': sum(r['цена'] > r['резерв'] + 1e-12 for r in x), 'самый длинный вход, токенов': max((sum(r['usage'][k] for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens')) for r in calls), default=0)}
    return out


def load(dirs):
    rows, bodies = [], {}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/summary.json', recursive=True)): rows += json.load(open(p))
        for p in sorted(glob.glob(d + '/**/bodies/*.json.xz', recursive=True)): b = json.loads(lzma.open(p).read()); key = b['модель'], b['набор'], b['повтор'], b['готово']; assert key not in bodies, ('тело дважды', key); bodies[key] = b
    whole = {(r['id'], r['модель'], r.get('тело построила')) for r in rows if r.get('конец') and r['конец'] not in OUT_OF}      # оборванный прогон, который потом повторён целиком, из счёта уходит; его траты остаются в целости
    rows = [r for r in rows if 'фаза' not in r or r['конец'] not in OUT_OF or (r['id'], r['модель'], r.get('тело построила')) not in whole]
    ids = collections.Counter((r['id'], r['модель'], r.get('тело построила')) for r in rows if 'фаза' in r); assert max(ids.values(), default=1) == 1, ('прогон дважды', [k for k, n in ids.items() if n > 1])
    return rows, bodies


def main(out, dirs):
    rows, bodies = load(dirs); good = [r for r in rows if 'фаза' in r]; res = {'модели': {}}
    for m in sorted({r['модель'] for r in good}):
        v = [r for r in good if r['модель'] == m]; j = joins([r for r in v if r['фаза'] == 'join']); b = builds([r for r in v if r['фаза'] == 'build'], bodies)
        x = [r for r in v if r['фаза'] == 'join']; far = {r['тело построила'] for r in x if r['ветвь'] == 'чужое тело'}; assert len(far) <= 1, far
        res['модели'][m] = {'стыки': j, **({'стыки на чужом теле': {'тело построила': far.pop(), **joins([r for r in x if r['ветвь'] != 'переходник' or r['набор'] in {q['набор'] for q in x if q['ветвь'] == 'чужое тело'}], 'чужое тело')}} if far else {}), 'стыки по наборам': {g: joins([r for r in v if r['фаза'] == 'join' and r['набор'] == g]) for g in sorted({r['набор'] for r in v if r['фаза'] == 'join'})}, 'переваривание': b,
                            'с нуля': describe([r for r in v if r['фаза'] == 'scratch' and r['конец'] not in OUT_OF]), 'кривые': curves(v), 'цены': prices(v, j, b)}
    res['целость'] = integrity(dirs, rows); json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); f = lambda x: '-' if x is None else f'{x:.4f}' if isinstance(x, float) else str(x)
    for m, r in res['модели'].items():
        print('\n===', m)
        for name, d in [('стык, ' + k, v) for k, v in r['стыки']['ветви'].items()] + [('переваривание', r['переваривание']['шаги']), ('с нуля', r['с нуля'])]: print(f'{name:18}', {k: f(v) for k, v in d.items()})
        for k in ('тело минус переходник', 'цена при равном исходе', 'по телам', 'по целости двух программ в теле', 'мощность', 'все прогоны, и без пары', 'задания'): print(k, json.dumps(r['стыки'].get(k), ensure_ascii=False))
        if 'стыки на чужом теле' in r: print('чужое тело', json.dumps({k: r['стыки на чужом теле'].get(k) for k in ('тело построила', 'ветви', 'чужое тело минус переходник', 'по целости двух программ в теле')}, ensure_ascii=False))
        for g, x in r['стыки по наборам'].items(): print('набор', g, json.dumps(x.get('тело минус переходник'), ensure_ascii=False))
        print('цепочки', json.dumps(r['переваривание']['цепочки'], ensure_ascii=False)); print('кривые', json.dumps(r['кривые'], ensure_ascii=False)); print('цены', json.dumps(r['цены'], ensure_ascii=False))
    print('целость', json.dumps(res['целость'], ensure_ascii=False))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2:])
