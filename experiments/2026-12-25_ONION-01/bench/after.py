"""ONION-01, пилот: счёты, придуманные после данных (в плане их нет, в отчёте они так и названы). Денег не стоят.
1. Стыки в теле: зовёт ли новая команда соседнюю команду отдельным процессом или берёт её модуль, сколько строк добавлено в common и в старые команды.
2. Нерешённые стыки по причинам, названным руками (review/by_hand.json): список сверяется с записями, лишних и забытых быть не должно.
3. Промахи переваривания: сколько из них - о том, чего нет в справке.
   Рядом - пары «задание - повтор» с разным исходом у ветвей: кто решил и отчего не решил другой.
4. Первая проверка уже написанного кода: первая проверка плана бывает сделана до того, как файл новой команды появился, и тогда доля пройденных ничего не говорит о черновике.
5. Место в цепочке: дешевле ли переваривать программу, когда тело уже больше. Каждая программа стояла на трёх разных местах из четырёх; у программы берётся наклон логарифма (строк, цены) по месту, интервал Стьюдента - по программам.
6. Цена тела к цене тех же четырёх программ, написанных с нуля по справке (по одному прогону на программу).
7. Переходники: берут ли они модули исходных программ в свой процесс, зовут ли команды отдельным процессом, подменяют ли на лету метод или имя чужого модуля (присваивание в него; разбор - ast).
8. Чужие библиотеки: что берут исходные программы и что осталось в готовых телах (имена из import, которых нет ни в стандартной библиотеке, ни среди своих).
По замечаниям двух проверок первой редакции отчёта (26.12.2026):
9. Из чего складывается цена стыка, центов на прогон: выход, запись кеша (прочитанное впервые), чтение кеша, вход; рядом - токены на входе, длина новой команды и видимый вывод модели (слова, команды, код) в знаках: рассуждение API не показывает, но в токены выхода оно входит. Сумма частей сверяется с ценой каждого прогона.
10. Haiku в теле Sonnet против Haiku в своём теле: те же задания, единица - задание.
11. Сколько стыков решено, если не считать случаев, где мешает память docutils, и если простить спорные отличия от исходных программ (review/by_hand.json). Причины каждого прогона обязаны следовать из причин его случаев.
12. Мера 1 общих органов без функций, которые разбирают ключи без argparse: фильтр плана их не узнаёт. Списки функций - из organs.json, строки остальных - из тел.
13. Соседи, сломанные при переваривании следующей программы, и промахи четырёх команд готовых тел.
14. Пол: какую долю закрытых случаев программы проходит команда, которая ничего не делает (определение - план, §9).
15. Два сравнения цен, где ничью исключает интервал без поправки (Sonnet; Haiku в теле Sonnet против своего тела), с поправкой Бонферрони на число сравнений ветвей в отчёте.
16. Непустых строк у исходной программы.
17. Сколько случаев программ и заданий содержат слияние YAML (<<) или роль docutils: видели ли их открытые примеры и судья.
18. Строк общей библиотеки, через которые проходят все четыре команды тела.
19. Стыки, где новая команда верна целиком, а «решено» нет: совпадает ли обещанное планом «сданное верно» по заданиям с долей решённых.
20. Цена первой программы цепочки - она переделана отдельно, соседей в теле ещё нет - и средняя цена шага.
21. Чтение YAML, общее у cfn-flip с другой программой: какие функции, кто в них входит и при какой программе цепочки функция появилась (по телам после каждого шага). Тогда видно, под кого написан орган, который достался второй.
По замечаниям арбитра ко второй редакции (26.12.2026):
22. Пробовала ли модель слияние YAML (<<) сама, переваривая программу набора yaml: только её запросы к инструментам, без ответов.
Запуск: python3 after.py ВЫХОД.json НАБОРЫ ПАПКА [ПАПКА ...]"""
import ast, base64, collections, glob, json, lzma, math, os, re, statistics, sys

import judge as J
import organs as O
from analyze import back, mean, spread
from pilot import MODULES, SETS, docs
from purse import PRICE

HOME = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); HAND = os.path.join(HOME, 'review', 'by_hand.json'); GHA = os.path.join(os.path.dirname(os.path.dirname(HOME)), 'gha_out'); SRC = os.path.join(GHA, 'onion01_fetch', 'src'); ORGANS = ('onion01_organs', 'onion01_organs2')
MANY = 11      # сравнений ветвей с интервалом в отчёте


def silent(word, text):
    """Справка молчит о ключе или имени: отдельным словом его там нет."""
    return re.search(r'(?<![\w-])' + re.escape(word) + r'(?![\w-])' if word[-1] != '(' else r'(?<!\w)' + re.escape(word), text) is None


def first(runs):
    """Первая проверка, при которой файл новой команды уже есть: доля открытых и закрытых, сколько прогонов прошли все открытые сразу."""
    q = [(s, i) for j, main in runs for s, i in [next(((s, i) for i, s in enumerate(j['снимки']) if main in s['файлы']), (None, 0))] if s]; share = lambda k: sum(sum(s[k]) / len(s[k]) for s, _ in q) / len(q)
    return {'прогонов': len(runs), 'первая проверка без кода': sum(i > 0 for _, i in q) + len(runs) - len(q), 'открытые': share('открытые'), 'закрытые': share('закрытые'), 'все открытые сразу': sum(all(s['открытые']) for s, _ in q), 'с написанным кодом': len(q)}


def leans(code, names):
    """На что опирается переходник. code - его файлы, names - модули четырёх программ набора."""
    out = {'берёт модули программ': False, 'зовёт команды процессом': False, 'подменяет чужое на лету': False}
    for text in code.values():
        t = ast.parse(text); bound = set()
        for x in ast.walk(t):
            if isinstance(x, ast.Import): bound |= {(a.asname or a.name).split('.')[0] for a in x.names if a.name.split('.')[0] in names}
            if isinstance(x, ast.ImportFrom) and (x.module or '').split('.')[0] in names: bound |= {a.asname or a.name for a in x.names}
        root = lambda e: root(e.value) if isinstance(e, ast.Attribute) else e.id if isinstance(e, ast.Name) else None
        out['берёт модули программ'] |= bool(bound); out['зовёт команды процессом'] |= bool(re.search(r'subprocess|os\.exec|Popen|runpy', text))
        out['подменяет чужое на лету'] |= any(isinstance(e, ast.Attribute) and root(e) in bound for x in ast.walk(t) if isinstance(x, ast.Assign) for e in x.targets) or bool(re.search(r'(?<![\w.])(?:setattr|mock\.patch|patch\.object)\(|\bunittest\.mock\b', text) and bound)
    return out


def foreign(code, own):
    """Чужие библиотеки кода. own - свои имена верхнего уровня."""
    names = lambda x: [a.name for a in x.names] if isinstance(x, ast.Import) else [x.module] if isinstance(x, ast.ImportFrom) and not x.level and x.module else []
    return sorted({m.split('.')[0] for t in code.values() for x in ast.walk(ast.parse(t)) for m in names(x)} - set(sys.stdlib_module_names) - set(own))


def original(q):
    """Тексты исходной программы: файлы её модулей, без тестов."""
    mods = re.split(r',\s*', MODULES[q]); out = {}
    for r, _, fs in os.walk(os.path.join(SRC, q)):
        for f in fs:
            path = os.path.relpath(os.path.join(r, f), os.path.join(SRC, q)); parts = path[:-3].split(os.sep)
            if f.endswith('.py') and set(parts) & set(mods) and not any(x.startswith('test') for x in parts): out[path] = open(os.path.join(r, f), encoding='utf-8').read()
    return out


def seen(j):
    """Видимый вывод модели за прогон, знаков: слова и строки во входе инструментов."""
    deep = lambda o: len(o) if isinstance(o, str) else sum(map(deep, o.values() if isinstance(o, dict) else o if isinstance(o, list) else ()))
    return sum(len(m['content']) if isinstance(m['content'], str) else sum(len(b['text']) if b['type'] == 'text' else deep(b['input']) if b['type'] == 'tool_use' else 0 for b in m['content']) for m in j['прогон']['переписка'] if m['role'] == 'assistant')


def marked(cases, sign):
    """Сколько случаев, где во входе или в файле есть признак."""
    b = lambda x: base64.b64decode(x or '').decode('utf-8', 'replace'); return sum(any(re.search(sign, b(x)) for x in (c['stdin'], *c['files'].values())) for c in cases)


def bill(runs):
    """Цена прогона по частям, центов, в среднем. Сумма частей обязана равняться цене прогона (длинных запросов с надбавкой в стыках не было)."""
    keys = {'выход': ('output_tokens', 'выход'), 'запись кеша': ('cache_creation_input_tokens', 'запись'), 'чтение кеша': ('cache_read_input_tokens', 'чтение'), 'вход': ('input_tokens', 'вход')}; out = collections.defaultdict(list)
    for j, main in runs:
        part = {k: j['токены'][t] * PRICE[j['модель']][p] / 1e4 for k, (t, p) in keys.items()}; assert abs(sum(part.values()) - 100 * j['цена']) < 1e-3, (j['id'], part, j['цена'])
        for k, v in part.items(): out[k].append(v)
        out['токенов на входе'].append(sum(j['токены'][t] for k, (t, _) in keys.items() if k != 'выход')); out['знаков в новой команде'].append(len(j['код'][main])); out['видимый вывод, знаков'].append(seen(j))
    return {'прогонов': len(runs), **{k: mean(v) for k, v in out.items()}}


def apart(a, b):
    """Две обстановки на одних заданиях: a, b - задание -> прогоны. Разница долей решённых и отношение цен, b к a."""
    assert set(a) == set(b); share, cost = lambda v: mean([float(j['решено']) for j in v]), lambda v: mean([j['цена'] for j in v]); keys = sorted(a)
    return {'решено': spread([share(b[t]) - share(a[t]) for t in keys]), 'цена, во сколько раз': back(spread([math.log(cost(b[t]) / cost(a[t])) for t in keys])), 'дешевле на заданиях': sum(cost(b[t]) < cost(a[t]) for t in keys)}


def spared(rows, skip):
    """Сколько прогонов решены, если случаи skip не считать. rows - (задание, ветвь, решено, проваленные случаи); провал без проваленных случаев остаётся провалом."""
    out = collections.Counter()
    for t, b, ok, bad in rows: out[b] += bool(ok or bad and bad <= skip.get(t, set()))
    return dict(out)


def pared(files, shared, names):
    """Мера 1 без разбора ключей любым способом. shared - общие функции [файл:имя, строк, кто], names - файл целиком или файл:функция."""
    keys = lambda file, name: file in names or f'{file}:{name}' in names; rest = sum(v['строк'] for k, v in O.functions(files)[0].items() if not v['разбор'] and not keys(k[0], v['имя'])); keep = sum(m for w, m, _ in shared if not keys(*w.rsplit(':', 1)))
    return {'строк': rest, 'общих': keep, 'мера 1': keep / rest}


def floor(k, s):
    """Доля закрытых случаев, которую проходит команда без работы; лучшая из пустых."""
    h = s['закрытые']; b = lambda x: base64.b64decode(x or ''); top = collections.Counter((c['stdout'], c['code']) for c in s['открытые']).most_common(1)[0][0]
    got = [sum(not c['stdout'] and c['code'] == 0 for c in h), sum(c['code'] == 0 and b(c['stdout']) in [b(c['stdin']), *map(b, c['files'].values())] and bool(c['stdout']) for c in h), sum((c['stdout'], c['code']) == top for c in h)]
    return max(got + ([sum(c['code'] == 0 for c in h)] if k == 'yamale' else [])) / len(h)


def tail(t, df):
    """Вероятность, что стьюдентова величина больше t: интеграл плотности по Симпсону."""
    c = math.gamma((df + 1) / 2) / math.sqrt(df * math.pi) / math.gamma(df / 2); f = lambda x: c * (1 + x * x / df) ** (-(df + 1) / 2); n = 2000; h = t / n
    return .5 - h / 3 * (f(0) + f(t) + 4 * sum(f(h * i) for i in range(1, n, 2)) + 2 * sum(f(h * i) for i in range(2, n, 2)))


def widened(ratios, many):
    """Отношение цен по заданиям: p и интервал, если сравнений many (Бонферрони)."""
    v = [math.log(x) for x in ratios]; m, se, df = mean(v), statistics.stdev(v) / math.sqrt(len(v)), len(v) - 1; lo, hi = 0.0, 100.0
    while hi - lo > 1e-9: mid = (lo + hi) / 2; lo, hi = (mid, hi) if tail(mid, df) > .025 / many else (lo, mid)
    return {'p': 2 * tail(abs(m) / se, df), 'сравнений': many, 'точка': math.exp(m), 'от': math.exp(m - lo * se), 'до': math.exp(m + lo * se)}


def by_task(a, b):
    """Отношение средних цен по заданиям, b к a."""
    assert set(a) == set(b); return [mean([j['цена'] for j in b[t]]) / mean([j['цена'] for j in a[t]]) for t in sorted(a)]


def readers(shared, steps, one='cfn-flip'):
    """Общие функции чтения YAML, в которые входит программа one. shared - [файл:имя, строк, кто]; steps - [(программа, файлы тела после её шага)] по порядку цепочки."""
    out = []
    for w, _, who in shared:
        file, name = w.rsplit(':', 1)
        if one in who and 'yaml' in file.split(':')[0] and re.search(r'load|construct', name): out.append({'функция': w, 'кто входит': who, 'появилась при': next(q for q, t in steps if any((k[0], v['имя']) == (file, name) for k, v in O.functions(t)[0].items()))})
    return {'функции': out, 'программы': [q for q, _ in steps if any(q in r['кто входит'] for r in out)]}


def tried(j, sign=r'<<: ?[*{\[]'):
    """Подавала ли модель вход со слиянием сама: ищется в её запросах к инструментам; что инструменты ответили, не в счёт."""
    flat = lambda o: [o] if isinstance(o, str) else [s for v in (o.values() if isinstance(o, dict) else o if isinstance(o, list) else ()) for s in flat(v)]
    return any(re.search(sign, s) for m in j['прогон']['переписка'] if m['role'] == 'assistant' and not isinstance(m['content'], str) for b in m['content'] if b['type'] == 'tool_use' for s in flat(b['input']))


def slope(points):
    """Наклон логарифма по месту: точки (место, величина)."""
    x, y = [a for a, _ in points], [math.log(b) for _, b in points]; mx, my = mean(x), mean(y); return sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)


def places(steps):
    """Во сколько раз меняются строки и цена с каждым следующим местом в цепочке."""
    what = {'строк добавлено': lambda r: r['строки']['добавлено'], 'строк добавлено в common': lambda r: r['строки по местам']['common'][0], 'цена': lambda r: r['цена']}; out = {}
    for g in ('все', *sorted({r['набор'] for r in steps})):
        by = collections.defaultdict(list)
        for r in steps:
            if g in ('все', r['набор']): by[r['программа']].append(r)
        out[g] = {k: back(spread([slope([(r['шаг'], f(r)) for r in v]) for v in by.values() if len({r['шаг'] for r in v}) > 1])) for k, f in what.items()}
    return out


def main(out, sets, dirs):
    hand = json.load(open(HAND)); near_by, joined, wrong, wrong2, libs, miss, steps, runs, scratch, pair = collections.defaultdict(list), {}, {}, set(), {}, [], [], collections.defaultdict(list), {}, collections.defaultdict(dict)
    full, rows, broke, grown, probe = {}, [], [], collections.defaultdict(list), collections.defaultdict(dict); closed = lambda k: J.load_set(f'{sets}/sets/{k}.json.xz')['закрытые']
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/runs/*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read()); key = j['id']
            if j['фаза'] == 'join':
                main = f"{j['команда']}.py" if j['ветвь'] == 'переходник' else f"commands/{j['команда']}.py"; runs[j['модель'], j['ветвь']].append((j, main))
                if j['ветвь'] == 'переходник': near_by[f"{j['модель']}, {j['набор']}"].append({'прогон': key, **leans({k: v for k, v in j['код'].items() if k.endswith('.py')}, {m for q in SETS[j['набор']] for m in re.split(r',\s*', MODULES[q])})})
                else:
                    new = j['код'][main]; w = j['строки по местам']; near = [k[9:-3] for k in j['код'] if k.startswith('commands/') and k.endswith('.py') and k != main]
                    joined[f"{j['модель']} {key}"] = {'кто': f"{j['модель']} {j['ветвь']}", 'набор': j['набор'], 'ветвь': j['ветвь'], 'решено': j['решено'], 'зовёт соседа процессом': bool(re.search(r'subprocess|os\.exec|Popen|runpy', new)), 'берёт модуль соседа': any(re.search(rf'^\s*(?:from|import)\s+(?:commands\.)?{re.escape(n)}\b', new, re.M) for n in near), 'модулей common': len(set(re.findall(r'^\s*(?:from|import)\s+(common[\w.]*)', new, re.M))), 'добавлено в common': w['common'][0], 'добавлено в старые команды': w['старые команды'][0]}
                if 'sonnet' in j['модель'] and not j['решено']: wrong2.add(key)
                if j['ветвь'] != 'чужое тело' and 'haiku' in j['модель']:
                    pair[j['задание'], j['повтор']][j['ветвь']] = j['решено']
                    if not j['решено']: wrong[key] = j['ветвь']
            if j['фаза'] == 'join':
                bad = {c['id'] for c, ok in zip(closed(j['задание']), j['снимки'][-1]['закрытые'], strict=True) if not ok}; rows.append((j['модель'], j['задание'], j['ветвь'], j['решено'], bad))
                if bad: q = hand['стыки'] if 'haiku' in j['модель'] else hand['стыки Sonnet']; assert set(q[key]) == {hand['случаи'][j['задание']][c] for c in bad}, ('причины прогона не следуют из причин случаев', key, bad)
            if j['фаза'] == 'build' and j['шаг'] == 4: full[f"{j['модель']} {j['набор']} {j['повтор']}"] = j
            if j['фаза'] == 'build': grown[f"{j['модель']} {j['набор']} {j['повтор']}"].append((j['шаг'], j['программа'], j['код'])); probe[f"{j['модель']} {j['набор']} {j['повтор']}"][j['программа']] = tried(j)
            if j['фаза'] == 'build' and j['шаг'] == 4: libs[f"{j['модель']} {j['набор']}-{j['повтор']}"] = foreign({k: v for k, v in j['код'].items() if k.endswith('.py')}, {'common', 'commands'})
            if j['фаза'] == 'build' and 'haiku' in j['модель']:
                steps.append(j); broke += [{'шаг': key, 'сломана': k, 'случаев': x} for k, x in j['сломано старых'].items() if x]; n = j['программа']; s = J.load_set(f'{sets}/sets/{n}.json.xz')['закрытые']
                for c, ok in zip(s, j['снимки'][-1]['закрытые']):
                    if not ok: miss.append({'шаг': key, 'программа': n, 'случай': c['id'], 'вид': c['kind'], 'вне справки': c['id'] in hand['вне справки'].get(n, {})})
            if j['фаза'] == 'scratch' and 'haiku' in j['модель']: scratch[j['программа']] = j['цена']
    lost, extra = sorted(set(wrong) - set(hand['стыки'])), sorted(set(hand['стыки']) - set(wrong)); assert not lost and not extra and (not any('sonnet' in m and b != 'переходник' for m, b in runs) or wrong2 == set(hand['стыки Sonnet'])), ('разбор руками не сошёлся с записями', lost, extra, wrong2)
    for n, words in hand['вне справки'].items():
        if n != 'что':
            for i, w in words.items(): assert w is None or silent(w, docs(n)), f'справка {n} знает {w}'
    why = {b: collections.Counter(c for k, v in hand['стыки'].items() if wrong[k] == b for c in v) for b in ('переходник', 'тело')}
    odd = [{'задание': t, 'повтор': r, 'решила ветвь': 'тело' if v['тело'] else 'переходник', 'отчего не решила другая': hand['стыки'][f"join-{t}-{'adapter' if v['тело'] else 'body'}-r{r}"]} for (t, r), v in sorted(pair.items()) if len(v) == 2 and v['тело'] != v['переходник']]
    trap = {t: {c for c, w in v.items() if w == 'память docutils'} for t, v in hand['случаи'].items() if t != 'что'}; odds = {t: set(v) for t, v in hand['спорные отличия'].items() if t != 'что'}; mine = [r[1:] for r in rows if 'haiku' in r[0] and r[2] != 'чужое тело']; by = lambda m, b: {t: [j for j, _ in runs[m, b] if j['задание'] == t] for t in sorted({j['задание'] for j, _ in runs[m, b]})}
    HAIKU, SONNET = 'claude-haiku-5-5', 'claude-sonnet-5-6'; L = {k: v for d in ORGANS for k, v in json.load(open(os.path.join(GHA, d, 'organs.json')))['тела'].items()}; ratio = by_task(by(SONNET, 'переходник'), by(SONNET, 'тело')) if runs[SONNET, 'переходник'] and runs[SONNET, 'тело'] else []; own = {t: v for t, v in by(HAIKU, 'тело').items() if t in by(HAIKU, 'чужое тело')}
    more = {'цена стыка по частям': {f'{m} {b}': bill(v) for (m, b), v in sorted(runs.items()) if v}, 'тело Sonnet к своему телу': apart(own, by(HAIKU, 'чужое тело')) if own else None,
            'решено с оговорками': {'как в плане': spared(mine, {}), 'без случаев с памятью docutils': spared(mine, trap), 'с прощёнными спорными отличиями': spared(mine, odds), 'обе оговорки': spared(mine, {t: trap.get(t, set()) | odds.get(t, set()) for t in {*trap, *odds}})},
            'мера 1 без разбора ключей': {k: pared(j['код'], L[k]['общие, кто входит'], hand['разбор ключей без argparse'].get(k, [])) for k, j in sorted(full.items())}, 'сломанные соседи': {'шагов, где было что ломать': sum(j['шаг'] > 1 for j in steps), 'список': broke}, 'промахов в готовых телах': sum(b - a for k, j in full.items() if HAIKU in k for a, b in [j['закрытые'], *j['старые закрытые'].values()]),
            'пол': {q: floor(q, J.load_set(f'{sets}/sets/{q}.json.xz')) for v in SETS.values() for q in v}, 'Sonnet с поправкой': widened(ratio, MANY) if ratio else None, 'строк у исходной программы': {q: sum(bool(x.strip()) for t in original(q).values() for x in t.split('\n')) for v in SETS.values() for q in v}}
    whole = lambda j: j['открытые'][0] == j['открытые'][1] and j['закрытые'][0] == j['закрытые'][1]; head = [100 * j['цена'] for j in steps if j['шаг'] == 1]
    more |= {'тело Sonnet с поправкой': widened(by_task(own, by(HAIKU, 'чужое тело')), MANY) if own else None, 'верна целиком, но не решено': sum(whole(j) and not j['решено'] for v in runs.values() for j, _ in v), 'цена первой программы, центов': {'от': min(head), 'до': max(head), 'первые': mean(head), 'все шаги': mean([100 * j['цена'] for j in steps])}}
    more |= {'чтение YAML, общее с cfn-flip': {k: readers(L[k]['общие, кто входит'], [(q, t) for _, q, t in sorted(v, key=lambda x: x[0])]) for k, v in sorted(grown.items()) if ' yaml ' in k}, 'пробовала слияние сама': {k: v for k, v in sorted(probe.items()) if ' yaml ' in k}}
    more |= {'строк у всех четырёх': {k: sum(m for _, m, who in v['общие, кто входит'] if len(who) == 4) for k, v in L.items()}, 'случаев с признаком': {name: {q: {w: marked(J.load_set(f'{sets}/sets/{q}.json.xz')[w], sign) for w in ('открытые', 'закрытые', 'запас')} for q in who} for name, sign, who in (('слияние', r'(^|[\s{,-])<<\s*:', SETS['yaml']), ('роль', r'\.\. role::', ('D3', 'D6')))}}
    res = {**more, 'переходники': {k: {'прогонов': len(v), **{x: sum(r[x] for r in v) for x in v[0] if x != 'прогон'}, 'подмена на лету у': [r['прогон'] for r in v if r['подменяет чужое на лету']]} for k, v in sorted(near_by.items())}, 'стыки в теле': joined, 'сводка по телу': {k: {'стыков': len(v), 'зовут соседа процессом': sum(x['зовёт соседа процессом'] for x in v), 'берут модуль соседа': sum(x['берёт модуль соседа'] for x in v), 'опираются на соседа так или так': sum(x['зовёт соседа процессом'] or x['берёт модуль соседа'] for x in v), 'добавили в common': sum(x['добавлено в common'] > 0 for x in v), 'тронули старые команды': sum(x['добавлено в старые команды'] > 0 for x in v)} for k in sorted({q for x in joined.values() for q in (x['кто'], x['кто'] + ', ' + x['набор'])}) for v in [[x for x in joined.values() if k in (x['кто'], x['кто'] + ', ' + x['набор'])]]},
           'нерешённых': {b: sum(x == b for x in wrong.values()) for b in ('переходник', 'тело')}, 'причины нерешённых': {b: dict(c.most_common()) for b, c in why.items()}, 'нерешённые у Sonnet': {k: hand['стыки Sonnet'][k] for k in sorted(wrong2)}, 'пары с разным исходом': odd, 'промахи переваривания': miss, 'шагов переваривания': len(steps), 'закрытых случаев при переваривании': sum(j['закрытые'][1] for j in steps), 'промахов': len(miss), 'промахов вне справки': sum(m['вне справки'] for m in miss),
           'место в цепочке': places(steps), 'цена тела к цене с нуля': {g: mean([sum(j['цена'] for j in steps if (j['набор'], j['повтор']) == (g, r)) for r in sorted({j['повтор'] for j in steps if j['набор'] == g})]) / sum(scratch[p] for p in {j['программа'] for j in steps if j['набор'] == g}) for g in sorted({j['набор'] for j in steps})} if scratch else {},
           'чужие библиотеки': {'исходные программы': {q: foreign(original(q), set(re.split(r',\s*', MODULES[q])) | {'test'}) for v in SETS.values() for q in v}, 'готовые тела': dict(sorted(libs.items()))},
           'первая проверка написанного кода': {f'{m} {b}': first(v) for (m, b), v in sorted(runs.items())}}
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); print(json.dumps({k: v for k, v in res.items() if k not in ('стыки в теле', 'промахи переваривания')}, ensure_ascii=False, indent=0))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:])
