"""Второй способ: главные числа пилота заново из сырых записей прогонов (runs/*.json.xz, bodies/*.json.xz), без кода analyze.py, pilot.py, purse.py и без summary.json. Сверка с pilot.json.
Запуск: python3 recount.py pilot.json ПАПКА [ПАПКА ...]"""
import glob, json, lzma, math, sys
from decimal import Decimal as D
from fractions import Fraction as F

LIST = {'claude-haiku-5-5': '0.10 0.125 0.01 0.50', 'claude-sonnet-5-6': '2 2.50 0.10 10'}      # вход, запись, чтение, выход - доллары за миллион
CUTOFF = {'кошелёк', 'сбой API'}; pilot = json.load(open(sys.argv[1])); bad = n = 0


def same(a, b, what, eps=2e-6):
    global bad, n
    n += 1; ok = (a is None and b is None) or (a is not None and b is not None and abs(float(a) - float(b)) <= eps * max(1, abs(float(b))))
    if not ok: bad += 1; print('НЕ СОШЛОСЬ', what, a, b)


def dollars(model, calls):
    total = D(0); p = [D(x) for x in LIST[model].split()]
    for c in calls:
        v = [D(c[k]) for k in ('input_tokens', 'cache_creation_input_tokens', 'cache_read_input_tokens', 'output_tokens')]
        total += sum(x * y for x, y in zip(p, v)) / 1_000_000 * (5 if 'haiku' in model and sum(v[:3]) > 100_000 else 1)
    return total


def student(df, area=.475):
    """Половина ширины интервала: где интеграл плотности Стьюдента от нуля равен 0,475. Своим счётом, без таблицы."""
    c = math.gamma((df + 1) / 2) / math.sqrt(df * math.pi) / math.gamma(df / 2); x = s = 0.0; h = 1e-4; f = lambda y: c * (1 + y * y / df) ** (-(df + 1) / 2)
    while s < area: s += h * f(x + h / 2); x += h
    return x


def middle(v): return sum(v) / len(v)


def lines(code): return sum(1 for k, s in code.items() if k.endswith('.py') for x in s.split('\n') if x.strip())


runs, bodies = {}, {}
for d in sys.argv[2:]:
    for f in glob.glob(d + '/**/runs/*.json.xz', recursive=True):
        j = json.loads(lzma.open(f).read()); shots = j['снимки']; last = shots[-1]; m = j['модель']; j['$'] = dollars(m, j['прогон']['вызовы']); key = (m, j['id'], j.get('тело построила'))
        same(j['цена'], j['$'], f'{j["id"]} цена'); same(j['закрытые'][0], sum(last['закрытые']), f'{j["id"]} закрытые'); same(j['открытые'][0], sum(last['открытые']), f'{j["id"]} открытые')
        same(last['файлы'] == j['код'], True, f'{j["id"]}: последний снимок - не тот код, что сдан'); same(j['строки']['строк стало'], lines(j['код']), f'{j["id"]}: строк кода')
        j['+'] = not [x for x in last['закрытые'] + last['открытые'] if not x] and sum(j['сломано старых'].values()) == 0; same(j['решено'], j['+'], f'{j["id"]} решено')
        j['='] = all(last['закрытые']) and all(last['открытые']); answered = {c['модель ответа'] for c in j['прогон']['вызовы']}; same(answered <= {m} or not answered, True, f'{j["id"]}: в ответах API другая модель {answered}')
        if j['фаза'] == 'join': new = [k for k in j['код'] if k in (j['команда'] + '.py', f'commands/{j["команда"]}.py')]; same(j['строки по местам']['новая команда'][0], lines({k: j['код'][k] for k in new}), f'{j["id"]}: строк новой команды'); same(sum(x[0] - x[1] for x in j['строки по местам'].values()), j['строки']['строк стало'] - j['строки']['строк было'], f'{j["id"]}: строки по местам не складываются')
        if key in runs and (runs[key]['конец'] in CUTOFF) == (j['конец'] in CUTOFF): raise SystemExit(f'прогон дважды: {key}')
        if key not in runs or runs[key]['конец'] in CUTOFF: runs[key] = j
    for f in glob.glob(d + '/**/bodies/*-4.json.xz', recursive=True): b = json.loads(lzma.open(f).read()); bodies[b['модель'], b['набор'], b['повтор']] = b
for m in sorted({k[0] for k in runs}):
    v = [j for k, j in runs.items() if k[0] == m]; live = [j for j in v if j['конец'] not in CUTOFF]; P = pilot['модели'][m]
    for other, block in (('тело', P['стыки']), ('чужое тело', P.get('стыки на чужом теле'))):
        cell = {}
        for j in live:
            if j['фаза'] == 'join' and j['ветвь'] in ('переходник', other): cell.setdefault((j['задание'], j['повтор']), {})[j['ветвь']] = j
        cell = {k: x for k, x in cell.items() if len(x) == 2}
        if not cell: continue
        by = {}
        for (t, _), x in sorted(cell.items()): by.setdefault(t, []).append((x['переходник'], x[other]))
        both = {}
        for (t, _), x in sorted(cell.items()):
            if x['переходник']['+'] and x[other]['+']: both.setdefault(t, []).append((x['переходник']['$'], x[other]['$']))
        q = block['цена при равном исходе']; same(q['пар'], sum(map(len, both.values())), f'{m} {other}: пар, решённых обеими'); same(sorted(q['задания']) == sorted(both), True, f'{m} {other}: задания, решённые обеими'); same(q['оценена'], len(both) > 3 and sum(map(len, both.values())) > 5, f'{m} {other}: хватает ли пар')
        gain = [float(sum(a['$'] - b['$'] for a, b in x) / len(x)) for x in by.values()]
        diff = [F(sum(b['+'] for _, b in x) - sum(a['+'] for a, _ in x), len(x)) for x in by.values()]; logs = [math.log(sum(b['$'] for _, b in x) / sum(a['$'] for a, _ in x)) for x in by.values()]
        g = block[other + ' минус переходник']; same(g['решено']['точка'], middle(diff), f'{m} {other}: разница решённых'); same(g['цена, во сколько раз']['точка'], math.exp(middle(logs)), f'{m} {other}: отношение цен', 1e-4)
        if len(diff) > 1:
            even = [math.log(sum(b for _, b in x) / sum(a for a, _ in x)) for x in both.values()]
            for name, w, got, back in (('разница', [float(x) for x in diff], g['решено'], lambda x: x), ('цена', logs, g['цена, во сколько раз'], math.exp), ('экономия', gain, g['экономия на стыке, долларов'], lambda x: x), *([('цена при равном исходе', even, q['во сколько раз'], math.exp)] if len(even) > 1 else [])):
                same(got['точка'], back(middle(w)), f'{m} {other}: {name}, точка', 1e-4); t = student(len(w) - 1); half = t * math.sqrt(sum((x - middle(w)) ** 2 for x in w) / (len(w) - 1) / len(w)); same(got['от'], back(middle(w) - half), f'{m} {other}: {name}, от', 1e-3); same(got['до'], back(middle(w) + half), f'{m} {other}: {name}, до', 1e-3)
        for b in ('переходник', other):
            w = [x[b] for x in cell.values()]; q = block['ветви'][b]; same(q['решено'], sum(x['+'] for x in w), f'{m} {b}: решено'); same(q['сданное верно'], sum(x['='] for x in w), f'{m} {b}: сданное верно'); same(q['упёрлись в предел'], sum('предел' in x['конец'] for x in w), f'{m} {b}: упёрлись в предел'); same(q['цена всего'], sum(x['$'] for x in w), f'{m} {b}: цена', 1e-4); same(q['прогонов'], len(w), f'{m} {b}: прогонов')
            same(q['доля закрытых'], middle([sum(x['снимки'][-1]['закрытые']) / len(x['снимки'][-1]['закрытые']) for x in w]), f'{m} {b}: доля закрытых')
        if other == 'тело' and 'окупаемость' in P['цены']:
            w = [sum(float(j['$']) for j in live if j['фаза'] == 'build' and (j['набор'], j['повтор']) == k[1:]) for k in bodies if k[0] == m]; q = P['цены']['окупаемость']; low = middle(gain) - student(len(gain) - 1) * math.sqrt(sum((x - middle(gain)) ** 2 for x in gain) / (len(gain) - 1) / len(gain)) if len(gain) > 1 else -1; got = q['стыков до окупаемости']
            same(q['цена тела'], middle(w), f'{m}: цена тела', 1e-4); same(got is not None, low > 0, f'{m}: печатать ли окупаемость')
            if got: same(got['точка'], middle(w) / middle(gain), f'{m}: окупаемость', 1e-3); same(got['до'], middle(w) / low, f'{m}: окупаемость, до', 1e-3)
    for ph, q in (('build', P['переваривание']['шаги']), ('scratch', P['с нуля'])):
        w = [j for j in live if j['фаза'] == ph]
        if w: same(q['прогонов'], len(w), f'{m} {ph}: прогонов'); same(q['цена всего'], sum(j['$'] for j in w), f'{m} {ph}: цена', 1e-4); same(q['закрытые все'], sum(all(j['снимки'][-1]['закрытые']) for j in w), f'{m} {ph}: закрытые все')
    for k, b in bodies.items():
        if k[0] == m:
            c = P['переваривание']['цепочки'][f'{k[1]}-{k[2]}']; same(c['строк тела'], lines(b['тело']), f'{k}: строк тела'); same(c['строк common'], lines({f: s for f, s in b['тело'].items() if f.startswith('common/')}), f'{k}: строк common')
            for p, x in b['закрытые'].items(): same(c['доля закрытых в готовом теле'][p], sum(x) / len(x), f'{k} {p}: доля закрытых в готовом теле')
    print(m, 'прогонов', len(v), 'из них оборвано стендом', len(v) - len(live), 'всего долларов', round(float(sum(j['$'] for j in v)), 4))
print('сверок', n, 'расхождений', bad); sys.exit(1 if bad else 0)
