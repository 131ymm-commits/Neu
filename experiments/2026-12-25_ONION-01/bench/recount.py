"""Второй способ: главные числа пилота заново из сырых записей прогонов (runs/*.json.xz), без кода analyze.py, purse.py и summary.json. Сверка с pilot.json.
Запуск: python3 recount.py pilot.json ПАПКА [ПАПКА ...]"""
import glob, json, lzma, math, sys
from decimal import Decimal as D

LIST = {'claude-haiku-5-5': '0.10 0.125 0.01 0.50', 'claude-sonnet-5-6': '2 2.50 0.10 10'}      # вход, запись, чтение, выход - доллары за миллион
pilot = json.load(open(sys.argv[1])); bad = n = 0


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


runs = {}
for d in sys.argv[2:]:
    for f in glob.glob(d + '/**/runs/*.json.xz', recursive=True):
        j = json.loads(lzma.open(f).read()); last = j['снимки'][-1]; m = j['модель']; runs.setdefault(m, []).append(j); j['$'] = dollars(m, j['прогон']['вызовы'])
        same(j['цена'], j['$'], f'{j["id"]} цена'); same(j['закрытые'][0], sum(last['закрытые']), f'{j["id"]} закрытые'); same(j['открытые'][0], sum(last['открытые']), f'{j["id"]} открытые')
        j['+'] = len(last['закрытые']) == sum(last['закрытые']) and sum(j['сломано старых'].values()) == 0; same(j['решено'], j['+'], f'{j["id"]} решено')
for m, v in sorted(runs.items()):
    P = pilot['модели'][m]; cut = ('кошелёк', 'сбой API'); J = {}
    for j in v:
        if j['фаза'] == 'join' and j['конец'] not in cut: J.setdefault(j['задание'], {}).setdefault(j['повтор'], {})[j['ветвь']] = j
    diff, logs = [], []
    for t in sorted(J):
        two = [x for x in J[t].values() if len(x) == 2]
        if not two: continue
        diff.append(sum(int(x['тело']['+']) - int(x['переходник']['+']) for x in two) / len(two)); logs.append(math.log(float(sum(x['тело']['$'] for x in two)) / float(sum(x['переходник']['$'] for x in two))))
    if diff:
        g = P['стыки']['тело минус переходник']; same(g['решено']['точка'], sum(diff) / len(diff), f'{m}: разница решённых'); same(g['цена, во сколько раз']['точка'], math.exp(sum(logs) / len(logs)), f'{m}: отношение цен', 1e-4)
    for b in ('переходник', 'тело'):
        w = [x[b] for t in J.values() for x in t.values() if b in x]
        if w: q = P['стыки']['ветви'][b]; same(q['решено'], sum(x['+'] for x in w), f'{m} {b}: решено'); same(q['цена всего'], sum(x['$'] for x in w), f'{m} {b}: цена', 1e-4); same(q['прогонов'], len(w), f'{m} {b}: прогонов')
    for ph, key in (('build', P['переваривание']['шаги']), ('scratch', P['с нуля'])):
        w = [j for j in v if j['фаза'] == ph and j['конец'] not in cut]
        if w: same(key['цена всего'], sum(j['$'] for j in w), f'{m} {ph}: цена', 1e-4); same(key['закрытые все'], sum(j['закрытые'][0] == j['закрытые'][1] for j in w), f'{m} {ph}: закрытые все')
    print(m, 'прогонов', len(v), 'всего долларов', round(float(sum(j['$'] for j in v)), 4))
print('сверок', n, 'расхождений', bad); sys.exit(1 if bad else 0)
