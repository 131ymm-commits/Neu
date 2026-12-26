"""ONION-01B, шаг 2: меры готовых тел (план - PLAN-BRANCHES.md). Денег не стоит, модель не вызывается.
1. python3 branch_measure.py смотреть ВЫХОД.json.xz НАБОРЫ_ВЕТВЕЙ ПАПКА_ПРОГОНА [--pilot]   - на раннере: какие строки исполняет каждая команда тела на закрытых случаях своей ветви.
   С --pilot туда же входят три тела пилота (Haiku, YAML) на случаях ветви «точно»: с ними сравнивается просьба.
2. python3 branch_measure.py тексты ПАПКА ПАПКА_ПРОГОНА   - списки функций для читателей; тело названо номером по жребию, ветвь читателю не видна.
3. python3 branch_measure.py счёт ВЫХОД.json НАБЛЮДЕНИЯ.json.xz ПАПКА_ПРОГОНА ПАПКА_МЕТОК   - числа по телам и сравнение ветвей.
Главная мера: доля исполнимых строк всего тела, по которым на закрытых случаях прошли две команды и больше. Разбор ключей исключён: фильтр пилота или метка args у обоих читателей.
Всё тело, а не папка common: новая просьба переносит в common и частный код, доля в common упала бы от одного переезда. Строки, а не функции: две программы, склеенные в одной функции через «если», общими строками не становятся."""
import collections, glob, json, lzma, math, os, random, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import count as C, texts as T      # noqa: E402  (count ставит в путь стенд пилота)
import organs as O                 # noqa: E402

BRANCH = {'точно': 'exact', 'правило': 'rule'}; unpack = lambda f: json.loads(lzma.open(f).read()); py = lambda files: {k: v for k, v in files.items() if k.endswith('.py')}
T90 = {1: 6.314, 2: 2.920, 3: 2.353, 4: 2.132, 5: 2.015, 6: 1.943, 7: 1.895, 8: 1.860, 9: 1.833, 10: 1.812}      # 95-й процентиль Стьюдента: двусторонний интервал 90 %


def ready(run):
    """Готовые тела прогона: имя -> (ветвь, повтор, состояние). Недостроенные не берутся."""
    out = {}
    for b, en in BRANCH.items():
        for f in sorted(glob.glob(f'{run}/{en}/bodies/{en}-r*-4.json.xz')): s = unpack(f); out[f'{en}-r{s["повтор"]}'] = (b, s['повтор'], s)
    return out


def pilot(): return {k: v for k, v in T.bodies().items() if k.startswith('haiku-yaml')}


def look(out, sets, run, *flags):
    import judge as J, trace as W
    S = {b: {p: J.load_set(f'{sets}/{en}/sets/{p}.json.xz')['закрытые'] for p in T.JOBS['кому нужно']['yaml']['программы']} for b, en in BRANCH.items()}; res = {}
    jobs = [(n, b, s['порядок'], s['тело']) for n, (b, _, s) in ready(run).items()] + ([(n, 'точно', order, files) for n, (_, order, files) in pilot().items()] if '--pilot' in flags else [])
    for n, b, order, files in jobs: res[n] = W.body(files, order, S[b]); print(n, {p: round(c['верно'], 4) for p, c in res[n]['команды'].items()}, flush=True)
    open(out, 'wb').write(lzma.compress(json.dumps(res, ensure_ascii=False).encode(), preset=9))


def masks(names):
    names = sorted(names); order = list(range(1, len(names) + 1)); random.Random('ONION-01B/номера тел').shuffle(order); return {n: f'body-{i:02d}' for n, i in zip(names, order)}


def listing(out, run):
    os.makedirs(out, exist_ok=True); r = ready(run); m = masks(r)
    for n, (_, _, s) in r.items(): v = T.functions(py(s['тело'])); open(f'{out}/{m[n]}.txt', 'w').write('\n\n'.join(f'=== {x["id"]} | {x["файл"]} | {x["имя"]} | {x["строк"]} lines\n{x["текст"]}' for x in v) + '\n'); print(m[n], 'функций', len(v), 'строк', sum(x['строк'] for x in v))


def ceiling(v, d, who):
    """По меткам одного читателя: доля строк с делом, нужным двум программам и больше; сколько строк уйдёт, если каждое такое дело сделать один раз; какой была бы тогда доля общих."""
    v = [{**x, 'дело': d[x['файл'], x['внешняя']]} for x in v]; jobs = C.shared('yaml', 'строго') - {'args'}; top = C.share(v, jobs); less = sum(C.vanish(v, jobs, who).values()) / C.size(v); return {'общее дело': top, 'повторы': less, 'если слить': (top - less) / (1 - less)}


def reading(g, big=8.0):
    """Слова о разнице по записанному заранее правилу; числа g - в пунктах."""
    if g['от'] is None: return 'не решено'
    if g['от'] > 0: return 'крупный прирост' if g['точка'] >= big else 'прирост есть, но не крупный' if g['до'] < big else 'прирост есть, крупный ли - не решено'
    return 'крупного прироста нет' if g['до'] < big else 'не решено'


def body(files, tr, labels):
    """Числа одного тела. labels - список словарей «номер функции -> дело» (по читателям)."""
    files = py(files); fs = T.functions(files); v = C.pieces(files); named = [C.named(fs, l) for l in labels]; auto = {('common/' + k[0], k[1]) for k, x in O.functions(files)[0].items() if x['разбор']}; args = lambda x, f: bool(named) and f(d[x['файл'], x['внешняя']] == 'args' for d in named); cut = len(C.BODY)
    goes = collections.defaultdict(set); [goes[f[cut:], a].add(p) for p, c in tr['команды'].items() for f, a, _ in c['вошла']]; at = lambda x: (x['файл'], x['строка']); two = lambda q: [x for x in q if len(goes[at(x)]) >= 2]; common = [x for x in v if x['файл'].startswith('common/')]; free = [x for x in common if at(x) not in auto]; tr = {**tr, 'куски': C.spans(files)}
    lib = [x for x in free if not args(x, all)]; share = lambda q: C.size(two(q)) / C.size(q) if C.size(q) else 0.0; by = lambda q: C.by_lines(tr, q)['доля'] if q else 0.0; whole = [x for x in v if at(x) not in auto and not args(x, all)]
    return {'главная': by(whole), 'главная, по функциям': share(whole), 'главная, args хотя бы у одного': by([x for x in v if at(x) not in auto and not args(x, any)]), 'строк без ключей': C.size(whole), 'читатели': [ceiling(whole, d, lambda x: goes[at(x)]) for d in named], 'мера 1': share(lib), 'мера 1, args хотя бы у одного': share([x for x in free if not args(x, any)]), 'мера 1, фильтр пилота': share(free), 'мера 1 со всеми функциями': share(common), 'по строкам': by(lib), 'всё тело, по строкам': by(v), 'строк в функциях': C.size(v), 'строк общей библиотеки': C.size(lib), 'строк кода': sum(bool(l.strip()) for t in files.values() for l in t.split('\n')), 'функций': len(v), 'верно': {p: c['верно'] for p, c in tr['команды'].items()},
            'общие функции': sorted(([f'{x["файл"][7:]}:{x["имя"]}', x['строк'], len(goes[at(x)])] for x in two(lib)), key=lambda x: -x[1])}


def gap(a, b, paired):
    """b минус a: точка и интервал Стьюдента 90 %. Парно - по повторам (порядок программ у пары один)."""
    if paired: d = [b[k] - a[k] for k in sorted(set(a) & set(b))]; m, df = st.mean(d), len(d) - 1; s = st.stdev(d) / math.sqrt(len(d)) if df else 0.0
    else: x, y = list(a.values()), list(b.values()); df = len(x) + len(y) - 2; m = st.mean(y) - st.mean(x); left = sum((v - st.mean(q)) ** 2 for q in (x, y) for v in q); s = math.sqrt(left / df * (1 / len(x) + 1 / len(y))) if df else 0.0
    return {'точка': m, 'от': m - T90[df] * s, 'до': m + T90[df] * s, 'степеней': df} if df else {'точка': m, 'от': None, 'до': None, 'степеней': 0}


def tally(out, seen, run, labels):
    tr = unpack(seen); r = ready(run); m = masks(r); lab = lambda n: [json.load(open(f'{labels}/{q}/{n}.json')) for q in 'AB']; res = {'тела': {}}
    for n, (b, k, s) in r.items(): res['тела'][n] = {'ветвь': b, 'повтор': k, **body(s['тело'], tr[n], lab(m[n]))}
    for n, (_, _, files) in pilot().items(): res['тела'][n] = {'ветвь': 'пилот', 'повтор': int(n[-1]), **body(files, tr[n], [json.load(open(f'{T.HOME}/labels/functions/{q}/{n}.json')) for q in 'AB'])}
    money = {}
    for b, en in BRANCH.items():
        rows = [x for x in json.load(open(f'{run}/{en}/summary.json')) if 'цена' in x]; money[b] = {'доллары': sum(x['цена'] for x in rows), 'шагов': len(rows), 'шаг': st.mean(x['цена'] for x in rows), 'вызовов': st.mean(x['вызовов инструментов'] for x in rows), 'концы': dict(collections.Counter(x['конец'] for x in rows))}
    col = lambda b, k: {x['повтор']: x[k] for x in res['тела'].values() if x['ветвь'] == b}; res['деньги'] = money; res['сравнения'] = {k: {'просьба: точно минус пилот': gap(col('пилот', k), col('точно', k), False), 'правило минус точно': gap(col('точно', k), col('правило', k), False), 'правило минус точно, парно': gap(col('точно', k), col('правило', k), True)} for k in ('главная', 'главная, по функциям', 'главная, args хотя бы у одного', 'мера 1', 'мера 1, args хотя бы у одного', 'мера 1, фильтр пилота', 'мера 1 со всеми функциями', 'по строкам', 'всё тело, по строкам', 'строк в функциях', 'строк без ключей', 'строк кода')}
    res['чтение'] = {n: reading({k: x if k == 'степеней' or x is None else 100 * x for k, x in g.items()}) for n, g in res['сравнения']['главная'].items()}
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    for n, x in res['тела'].items(): print(n, x['ветвь'], 'главная', round(100 * x['главная'], 1), 'по функциям', round(100 * x['главная, по функциям'], 1), 'если слить', [round(100 * q['если слить'], 1) for q in x['читатели']], 'мера 1', round(100 * x['мера 1'], 1), 'по строкам', round(100 * x['по строкам'], 1), 'всё тело', round(100 * x['всё тело, по строкам'], 1), 'строк', x['строк в функциях'], 'верно', {p: round(v, 3) for p, v in x['верно'].items()})
    print(json.dumps(res['сравнения']['главная'], ensure_ascii=False), res['чтение'])


if __name__ == '__main__': {'смотреть': look, 'тексты': listing, 'счёт': tally}[sys.argv[1]](*sys.argv[2:])
