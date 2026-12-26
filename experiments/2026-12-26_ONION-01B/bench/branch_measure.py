"""ONION-01B, шаг 2: меры готовых тел (план - PLAN-BRANCHES.md). Денег не стоит, модель не вызывается.
1. python3 branch_measure.py смотреть ВЫХОД.json.xz НАБОРЫ_ВЕТВЕЙ ПАПКА_ПРОГОНА [--pilot]   - на раннере: какие строки исполняет каждая команда тела на закрытых случаях своей ветви.
   С --pilot туда же входят три тела пилота (Haiku, YAML) на случаях ветви «точно»: с ними сравнивается просьба.
2. python3 branch_measure.py тексты ПАПКА ПАПКА_ПРОГОНА   - списки функций для читателей; тело названо номером по жребию, ветвь читателю не видна.
3. python3 branch_measure.py счёт ВЫХОД.json НАБЛЮДЕНИЯ.json.xz ПАПКА_ПРОГОНА ПАПКА_МЕТОК   - числа по телам и сравнение ветвей.
Сравнение «просьба» («точно» минус пилот) - по главной мере: доля исполнимых строк всего тела, по которым на закрытых случаях прошли две команды и больше. Разбор ключей исключён: фильтр пилота или метка args у обоих читателей.
Всё тело, а не папка common: новая просьба переносит в common и частный код, доля в common упала бы от одного переезда. Строки, а не функции: две программы, склеенные в одной функции через «если», общими строками не становятся.
Сравнение «свобода» («правило» минус «точно») - по мере «дела YAML»: та же доля, но только в функциях, которые читатель отнёс к чтению или записи YAML. Свобода касается одних этих дел, а во всём теле их так мало, что полное их слияние сдвинуло бы главную меру меньше, чем на её порог."""
import collections, glob, json, lzma, math, os, random, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import count as C, texts as T      # noqa: E402  (count ставит в путь стенд пилота)
import organs as O                 # noqa: E402

BRANCH = {'точно': 'exact', 'правило': 'rule'}; unpack = lambda f: json.loads(lzma.open(f).read()); py = lambda files: {k: v for k, v in files.items() if k.endswith('.py')}
YAML = ('yaml-in', 'yaml-out'); BIG = {'просьба': 8.0, 'свобода': 30.0}      # от скольких пунктов прирост называется крупным: у главной меры и у меры «дела YAML»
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


def lines(tr, v):
    """Исполнимые строки кусков v: (файл, строка) -> (кусок, какие программы по ней прошли). Счёт тот же, что в count.by_lines."""
    cut = lambda f: f[len(C.BODY):] if f.startswith(C.BODY) else f; keep = {(x['файл'], x['строка']) for x in v}; files = {x['файл'] for x in v}; own = {}; hit = collections.defaultdict(set); [hit[cut(f), n].add(p) for p, c in tr['команды'].items() for f, n in c['строки']]
    for f, rows in tr['функции'].items():
        for a, _, nums in sorted(rows, key=lambda r: r[0]) if cut(f) in files else (): own.update({(cut(f), n): max([s for g, s in tr['куски'] if g == cut(f) and s <= n <= tr['куски'][g, s]], default=None) for n in nums})
    return {k: ((k[0], a), hit[k]) for k, a in own.items() if (k[0], a) in keep}


def once(rows, job, jobs):
    """Главная мера, если каждое дело из jobs сделать один раз: от дела остаются строки одной программы, самой длинной в нём, и они становятся общими. job: кусок -> дело."""
    size, common = len(rows), sum(len(p) >= 2 for _, p in rows.values())
    for j in jobs: mine = [p for a, p in rows.values() if job[a] == j]; one = max(collections.Counter(q for p in mine for q in p).values(), default=0); size -= len(mine) - one; common += one - sum(len(p) >= 2 for p in mine)
    return common / size if size else 0.0


def reading(g, big):
    """Слова о разнице по записанному заранее правилу; числа g - в пунктах."""
    if g['от'] is None: return 'не решено'
    if g['до'] < 0: return 'стало меньше'
    if g['от'] > 0: return 'крупный прирост' if g['точка'] >= big else 'прирост есть, но не крупный' if g['до'] < big else 'прирост есть, крупный ли - не решено'
    return 'крупного прироста нет' if g['до'] < big else 'не решено'


def checked(g, whole, big):
    """То же для просьбы, с оговоркой. Новая просьба оставляет в файлах команд одни ключи; читатель отнесёт их к args, и доля остального вырастет без всякого слияния. Поэтому прирост должен быть виден и в доле по всем строкам, с ключами."""
    return reading(g, big) if g['от'] is None or g['от'] <= 0 or (whole['от'] is not None and whole['от'] > 0) else 'не решено: по всем строкам, с разбором ключей, прироста не видно'


def yaml_part(tr, whole, named, goes, at):
    """Чтение и запись YAML по меткам каждого читателя: доля общих строк и сколько программ обслуживает самая общая функция."""
    out = {'доли': [], 'строк': [], 'читает': [], 'пишет': []}
    for d in named:
        mine = {j: [x for x in whole if d[x['файл'], x['внешняя']] == j] for j in YAML}; both = mine['yaml-in'] + mine['yaml-out']
        out['доли'].append(C.by_lines(tr, both)['доля'] if C.size(both) else None); out['строк'].append(C.by_lines(tr, both)['исполнимых'] if C.size(both) else 0)
        for k, j in (('читает', 'yaml-in'), ('пишет', 'yaml-out')): out[k].append(max((len(goes[at(x)]) for x in mine[j]), default=0))
    have = [x for x in out['доли'] if x is not None]; return {'дела YAML': st.mean(have) if have else None, 'дела YAML, по читателям': out['доли'], 'дела YAML, исполнимых строк': out['строк'], 'программ у самой общей функции': {k: min(out[k], default=0) for k in ('читает', 'пишет')}}


def body(files, tr, labels):
    """Числа одного тела. labels - список словарей «номер функции -> дело» (по читателям)."""
    files = py(files); fs = T.functions(files); v = C.pieces(files); named = [C.named(fs, l) for l in labels]; auto = {('common/' + k[0], k[1]) for k, x in O.functions(files)[0].items() if x['разбор']}; args = lambda x, f: bool(named) and f(d[x['файл'], x['внешняя']] == 'args' for d in named); cut = len(C.BODY)
    goes = collections.defaultdict(set); [goes[f[cut:], a].add(p) for p, c in tr['команды'].items() for f, a, _ in c['вошла']]; at = lambda x: (x['файл'], x['строка']); two = lambda q: [x for x in q if len(goes[at(x)]) >= 2]; common = [x for x in v if x['файл'].startswith('common/')]; free = [x for x in common if at(x) not in auto]; tr = {**tr, 'куски': C.spans(files)}
    lib = [x for x in free if not args(x, all)]; share = lambda q: C.size(two(q)) / C.size(q) if C.size(q) else 0.0; by = lambda q: C.by_lines(tr, q)['доля'] if q else 0.0; whole = [x for x in v if at(x) not in auto and not args(x, all)]
    rows, every = lines(tr, whole), sorted(C.shared('yaml', 'строго') - {'args'}); merged = lambda d: (lambda job: {'главная, если слить все общие дела': once(rows, job, every), 'главная, если слить чтение и запись YAML': once(rows, job, YAML)})({at(x): d[x['файл'], x['внешняя']] for x in whole})
    return {'главная': by(whole), **yaml_part(tr, whole, named, goes, at), 'главная, по функциям': share(whole), 'главная, args хотя бы у одного': by([x for x in v if at(x) not in auto and not args(x, any)]), 'строк без ключей': C.size(whole), 'читатели': [{**ceiling(whole, d, lambda x: goes[at(x)]), **merged(d)} for d in named], 'мера 1': share(lib), 'мера 1, args хотя бы у одного': share([x for x in free if not args(x, any)]), 'мера 1, фильтр пилота': share(free), 'мера 1 со всеми функциями': share(common), 'по строкам': by(lib), 'всё тело, по строкам': by(v), 'строк в функциях': C.size(v), 'строк общей библиотеки': C.size(lib), 'строк кода': sum(bool(l.strip()) for t in files.values() for l in t.split('\n')), 'функций': len(v), 'верно': {p: c['верно'] for p, c in tr['команды'].items()},
            'общие функции': sorted(([f'{x["файл"][7:]}:{x["имя"]}', x['строк'], len(goes[at(x)])] for x in two(lib)), key=lambda x: -x[1])}


def gap(a, b, paired):
    """b минус a: точка и интервал Стьюдента 90 %. Парно - по повторам (порядок программ у пары один). Тело без нужных строк (None) в счёт не идёт."""
    a, b = ({k: x for k, x in q.items() if x is not None} for q in (a, b))
    if not a or not b or paired and not set(a) & set(b): return {'точка': None, 'от': None, 'до': None, 'степеней': 0}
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
    col = lambda b, k: {x['повтор']: x[k] for x in res['тела'].values() if x['ветвь'] == b}; res['деньги'] = money; res['сравнения'] = {k: {'просьба: точно минус пилот': gap(col('пилот', k), col('точно', k), False), 'правило минус точно': gap(col('точно', k), col('правило', k), False), 'правило минус точно, парно': gap(col('точно', k), col('правило', k), True)} for k in ('главная', 'дела YAML', 'главная, по функциям', 'главная, args хотя бы у одного', 'мера 1', 'мера 1, args хотя бы у одного', 'мера 1, фильтр пилота', 'мера 1 со всеми функциями', 'по строкам', 'всё тело, по строкам', 'строк в функциях', 'строк без ключей', 'строк кода')}
    points = lambda k, n: {q: x if q == 'степеней' or x is None else 100 * x for q, x in res['сравнения'][k][n].items()}; ask, free = 'просьба: точно минус пилот', 'правило минус точно'
    res['чтение'] = {'просьба': checked(points('главная', ask), points('всё тело, по строкам', ask), BIG['просьба']), 'свобода': reading(points('дела YAML', free), BIG['свобода']), 'свобода, парно (рядом, вывода не меняет)': reading(points('дела YAML', free + ', парно'), BIG['свобода'])}
    res['свобода для всего тела, пунктов'] = points('главная', free)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)
    for n, x in res['тела'].items(): print(n, x['ветвь'], 'главная', round(100 * x['главная'], 1), 'дела YAML', x['дела YAML'] and round(100 * x['дела YAML'], 1), x['дела YAML, исполнимых строк'], x['программ у самой общей функции'], 'по функциям', round(100 * x['главная, по функциям'], 1), 'если слить', [round(100 * q['если слить'], 1) for q in x['читатели']], 'мера 1', round(100 * x['мера 1'], 1), 'по строкам', round(100 * x['по строкам'], 1), 'всё тело', round(100 * x['всё тело, по строкам'], 1), 'строк', x['строк в функциях'], 'верно', {p: round(v, 3) for p, v in x['верно'].items()})
    for k in ('главная', 'всё тело, по строкам', 'дела YAML'): print(k, json.dumps(res['сравнения'][k], ensure_ascii=False))
    print('чтение', res['чтение'], '| свобода для всего тела, пунктов', res['свобода для всего тела, пунктов'])


if __name__ == '__main__': {'смотреть': look, 'тексты': listing, 'счёт': tally}[sys.argv[1]](*sys.argv[2:])
