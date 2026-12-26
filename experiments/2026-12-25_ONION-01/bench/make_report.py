"""ONION-01, пилот: отчёт собирается из report.tmpl.md; числа - выражениями {{...}} по json прогонов, руками в текст не вписано ни одного.
Вызов: make_report.py ПАПКА_РАЗБОРА            собрать REPORT-PILOT.md
       make_report.py ПАПКА_РАЗБОРА --check    собрать заново и сравнить с файлом; код 1 - отчёт правили руками или данные другие"""
import glob, json, math, os, re, sys

H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); G = os.path.join(os.path.dirname(os.path.dirname(H)), 'gha_out'); NAME = os.path.join(H, 'REPORT-PILOT.md')
HAIKU, SONNET = 'claude-haiku-5-5', 'claude-sonnet-5-6'
BRANCH = {'переходник': 'переходник', 'тело': 'общее тело', 'чужое тело': 'тело от Sonnet'}


def f(x, d=2): return '—' if x is None or x != x else f'{round(x, d) + 0.0:.{d}f}'.replace('.', ',').replace('-', '−')      # + 0.0 убирает «минус ноль»
def pc(x, d=0): return '—' if x is None else f(100 * x, d)
def n(x): return '—' if x is None else f'{int(round(x)):,}'.replace(',', ' ')
def iv(s, d=2): return f'{f(s["точка"], d)} (от {f(s["от"], d)} до {f(s["до"], d)})' if 'от' in s else f(s['точка'], d)
def usd(x): return '—' if x is None else f(x, 3 if abs(x) < 1 else 2)


def branches(j, names=('переходник', 'тело')):
    """Таблица ветвей: полные пары."""
    out = ['| мера | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)]; v = [j['ветви'][b] for b in names]
    rows = [('прогонов в парах', lambda x: n(x['прогонов'])), ('решено', lambda x: f"{x['решено']} ({pc(x['решено'] / x['прогонов'])} %)"), ('прошли все открытые случаи', lambda x: n(x['открытые все'])), ('прошли все закрытые случаи', lambda x: n(x['закрытые все'])),
            ('доля закрытых случаев', lambda x: f(x['доля закрытых'])), ('новая команда верна целиком', lambda x: n(x['сданное верно'])), ('сломали старую команду', lambda x: n(x['сломали старые'])), ('упёрлись в предел', lambda x: n(x['упёрлись в предел'])), ('цена прогона, центов', lambda x: f(100 * x['цена средняя'], 2)), ('цена одного решённого, центов', lambda x: '—' if x['цена решённого'] is None else f(100 * x['цена решённого'], 2)),
            ('вызовов инструментов', lambda x: f(x['вызовов инструментов'], 1)), ('строк добавлено', lambda x: f(x['строк добавлено'], 0)), ('токенов на выходе', lambda x: n(x['выход, токенов']))]
    return '\n'.join(out + [f'| {name} | ' + ' | '.join(g(x) for x in v) + ' |' for name, g in rows])


def equal(j):
    """Цена при равном исходе - или слова, что пилот её не оценил."""
    q = j['цена при равном исходе']; names = ', '.join(q['задания']) or 'нет'
    return (f"цена в теле к цене переходника: {iv(q['во сколько раз'])}" if q['оценена'] else 'цену пилот не оценил (для этого мало пар, решённых обеими)') + f"; пар, решённых обеими ветвями, — {q['пар']}, задания: {names}"


def payback(p):
    q = p.get('окупаемость')
    if not q: return 'Окупаемость не считалась: нет готового тела или пар.'
    s, k = q['экономия на стыке'], q['стыков до окупаемости']; head = f"Экономия тела на одном стыке: {iv({x: (100 * v if x != 'единиц' else v) for x, v in s.items()}, 2)} цента. "
    return head + (f"Тело стоит {f(100 * q['цена тела'], 1)} цента и окупилось бы за {f(k['точка'], 0)} стыков (от {f(k['от'], 0)} до {f(k['до'], 0)}); экономия принята постоянной, хотя мерился только первый стык." if k else 'Интервал захватывает ноль или лежит ниже него, поэтому окупаемость не определена.')


def power(j):
    q = j.get('мощность'); need = q and q['доля решённых: заданий на разницу 0,2']
    if not q: return 'не считалась'
    if isinstance(need, str): return need
    return f"{need} заданий по точечной оценке разброса, {q['доля решённых: то же по верхней границе разброса']} по верхней границе; порог — 40, доля решённых главной мерой {'годится' if q['доля решённых годится главной мерой (не больше 40 заданий)'] else 'не годится'}"


def places(j, names=('переходник', 'тело')):
    out = ['| куда ушли строки, в среднем на прогон (добавлено / убрано) | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)]; v = [j['ветви'][b]['строк по местам'] for b in names]
    return '\n'.join(out + [f'| {w} | ' + ' | '.join(f'{f(x[w][0], 0)} / {f(x[w][1], 0)}' for x in v) + ' |' for w in v[0]])


def curves(c, names):
    """Самообман по попыткам: на первой проверке и в конце тех же прогонов."""
    out = ['| работа | прогонов с проверками | открытые: первая проверка → конец | закрытые: первая проверка → конец | разрыв: первая → изменение к концу | открытые все, закрытые не все |', '|---|---|---|---|---|---|']
    for k, title in names.items():
        q = c.get(k)
        if q and q['с проверками']: a, e = q['первая проверка'], q['конец']; out.append(f"| {title} | {q['с проверками']} | {f(a[0])} → {f(e[0])} | {f(a[1])} → {f(e[1])} | {f(q['разрыв: первая проверка'], 3)} → {f(q['разрыв: от первой проверки до конца'], 3)} | {q['все открытые прошли, закрытые не все']} из {q['прогонов']} |")
    return '\n'.join(out)


def own(job='onion01_own'): return json.load(open(os.path.join(G, job, 'own.json')))      # bench/own.py: строки без файлов, скопированных из установленных библиотек


def scratch(rows):
    o = own(); out = ['| программа | цена, центов | открытые | закрытые | своих строк | скопировано из библиотек |', '|---|---|---|---|---|---|']
    return '\n'.join(out + [f"| {r['программа']} | {f(100 * r['цена'], 1)} | {r['открытые'][0]} из {r['открытые'][1]} | {r['закрытые'][0]} из {r['закрытые'][1]} | {n(q['своих строк'])} | {n(sum(q['чужие файлы'].values()))} |" for r in rows if r.get('фаза') == 'scratch' for q in [o[f"{r['модель']} {r['id']}"]]])


def per_line(c, model=HAIKU):
    """Доллары на тысячу добавленных строк; «с нуля» - по своим строкам."""
    v = [r for k, r in own().items() if r['фаза'] == 'scratch' and k.startswith(model)]; x = dict(c['за тысячу добавленных строк']); x['с нуля'] = 1000 * sum(r['цена'] for r in v) / sum(r['своих строк'] for r in v)
    return '; '.join(f'{k} — {f(q)}' for k, q in x.items())


def tasks(j, other='тело'):
    out = [f'| задание | решено: переходник | решено: {BRANCH[other]} | доля закрытых: переходник | {BRANCH[other]} | цена, центов: переходник | {BRANCH[other]} |', '|---|---|---|---|---|---|---|']
    for t, v in j['задания'].items(): a, b = v['решено']; k = v['повторов']; out.append(f"| {t} | {a} из {k} | {b} из {k} | " + ' | '.join(f(x) for x in v['доля закрытых']) + ' | ' + ' | '.join(f(100 * x, 1) for x in v['цена']) + ' |')
    return '\n'.join(out)


def bodies(b):
    out = ['| тело | порядок | цена, центов | строк тела / исходников | дословно | доля закрытых у четырёх команд |', '|---|---|---|---|---|---|']
    for k, v in b['цепочки'].items():
        w = v.get('доля закрытых в готовом теле')
        out.append(f"| {k} | {', '.join(v['порядок'])} | {f(100 * v['цена'], 1)} | " + (f"{n(v['строк тела'])} / {n(v['строк исходников'])} | {pc(v['дословно из исходников'])} % | " + ', '.join(f'{p} {f(x)}' for p, x in w.items()) if w else f"не закончено, шагов {v['шагов']} | — | —") + ' |')
    return '\n'.join(out)


def rules(bodies='onion01_build/build', joined='onion01_join1/join'):
    """Что решили правила трат: ворота по телам и остановка после первого повтора (bench/rules.py)."""
    sys.path.insert(0, os.path.join(H, 'bench')); import rules as R
    return R.repeats(os.path.join(G, bodies), os.path.join(G, joined))


def organs(jobs=('onion01_organs', 'onion01_organs2', 'onion01_organs3')):
    """Общие органы: мера 1 по телам, мера 2 по стыкам (bench/organs.py, план §10)."""
    T, J2 = {}, {}
    for job in jobs: j = json.load(open(os.path.join(G, job, 'organs.json'))); T |= j['тела']; J2 |= j['стыки']
    name = lambda k: f"{'Haiku' if k.startswith(HAIKU) else 'Sonnet'}, {'-'.join(k.split()[1:])}"
    lean = after()['мера 1 без разбора ключей']; four = after()['строк у всех четырёх']
    out = ['| тело | строк в функциях общей библиотеки | работают на две программы и больше | мера 1 | без разбора ключей † | через них проходят все четыре, строк † |', '|---|---|---|---|---|---|'] + [f"| {name(k)} | {n(r['строк в функциях'] - r['строк разбора командной строки'])} | {n(r['строк общих'])} | {pc(r['мера 1'], 1)} % | {pc(lean[k]['мера 1'], 1)} % | {n(four[k])} |" for k, r in sorted(T.items())]
    rows = [(k, r['ветвь'], r['мера 2']) for k, r in J2.items() if r.get('мера 2') is not None]; say = []
    for title, m, b in (('Haiku в своём теле', HAIKU, 'тело'), ('Haiku в теле Sonnet', HAIKU, 'чужое тело'), ('Sonnet в своём теле', SONNET, 'тело')):
        v = [x for k, w, x in rows if k.startswith(m) and w == b]
        if v: say.append(f"{title} — {pc(sum(v) / len(v))} % (от {pc(min(v))} до {pc(max(v))}, стыков {len(v)})")
    return '\n'.join(out) + '\n\n*Мера 2* — какая часть строк общей библиотеки, которые исполняет новая команда, взята из органов, общих для старых команд. В среднем: ' + '; '.join(say) + '.'


def share_common(jobs=('onion01_organs', 'onion01_organs2'), model=HAIKU):
    """Края меры 1 по телам одной модели."""
    v = [r['мера 1'] for job in jobs for k, r in json.load(open(os.path.join(G, job, 'organs.json')))['тела'].items() if k.startswith(model)]; return min(v), max(v)


def share_pared(a): v = [x['мера 1'] for x in a['мера 1 без разбора ключей'].values()]; return min(v), max(v)      # края меры 1 без разбора ключей, по всем телам


def bodies_of(jobs=('onion01_organs', 'onion01_organs2')):
    T = {}
    for job in jobs: T |= json.load(open(os.path.join(G, job, 'organs.json')))['тела']
    return T


def merges(job='onion01_merge'):
    """Кто читает файл со слиянием (<<): исходные программы и четыре тела yaml (bench/heir.py, просьбы - review/merge.json). Жирным - ответ не как у исходной. Последние две строки - кто делит с cfn-flip чтение YAML (bench/organs.py) и под кого общий читатель написан: при какой программе цепочки появилась первая из общих функций (bench/after.py)."""
    v = [r for r in json.load(open(os.path.join(G, job, 'merge.json'))) if r['случай'] == 'merge']; T = after()['чтение YAML, общее с cfn-flip']; bodies = list(dict.fromkeys(r['тело'] for r in v)); model = lambda b: SONNET if 'sonnet' in b else HAIKU; turn = lambda b: re.search(r'yaml-r(\d)-', b)[1]; word = lambda r: 'отказ' if r['код'] else 'читает'
    out = ['| файл со слиянием | исходная | ' + ' | '.join(f"{'Sonnet' if model(b) == SONNET else 'Haiku'}, yaml-{turn(b)}" for b in bodies) + ' |', '|---|---|' + '---|' * len(bodies)]
    for p in dict.fromkeys(r['программа'] for r in v):
        row = {r['тело']: r for r in v if r['программа'] == p}; first = {word(r['исходная']) for r in row.values()}; assert len(first) == 1 and len(row) == len(bodies)
        out.append(f'| {p} | {first.pop()} | ' + ' | '.join(word(row[b]['в теле']) if row[b]['тело отвечает как исходная'] else f"**{word(row[b]['в теле'])}**" for b in bodies) + ' |')
    got = {b: T[f'{model(b)} yaml {turn(b)}'] for b in bodies}; first = lambda x: min((r['появилась при'] for r in x['функции']), key=x['программы'].index) if x['функции'] else None
    for b in bodies:      # разошлась одна программа, и не та, под которую читатель написан; нет общего читателя - нет и расхождения
        odd = [r['программа'] for r in v if r['тело'] == b and not r['тело отвечает как исходная']]; assert len(odd) == (first(got[b]) is not None) and all(p in got[b]['программы'] and p != first(got[b]) for p in odd), (b, odd)
    return '\n'.join(out + ['| чтение YAML общее у | — | ' + ' | '.join(', '.join(got[b]['программы']) or 'cfn-flip ни с кем' for b in bodies) + ' |', '| общий читатель написан под | — | ' + ' | '.join(first(got[b]) or '—' for b in bodies) + ' |'])


def bills(a, model=SONNET):
    """Из чего складывается цена прогона, центов."""
    v = [a['цена стыка по частям'][f'{model} {b}'] for b in ('переходник', 'тело')]; row = lambda t, g: f'| {t} | {f(g(v[0]), 1)} | {f(g(v[1]), 1)} | {f(g(v[1]) - g(v[0]), 1)} |'
    return '\n'.join(['| цена прогона, центов | переходник | общее тело | прибавка в теле |', '|---|---|---|---|', row('вывод модели: рассуждение, команды, код', lambda x: x['выход']), row('прочитанное впервые', lambda x: x['запись кеша']), row('перечитанное', lambda x: x['чтение кеша'] + x['вход'])])


def edges(h):
    """Порог окупаемости через общие перемены по ценам пилота, в размерах исходных программ: края по наборам и по двум способам. Первый способ берёт цену строки перемены по строке стыка, второй, как в замысле, - по строке, написанной с нуля. Программы, написанные с нуля, короче исходных, поэтому делить постройку на их цену целиком нельзя: перемены мерены в размерах исходных."""
    o, v = own(), [changes(h, g) for g in ('yaml', 'разные')]
    for g in ('yaml', 'разные'):
        c = h['переваривание']['цепочки'][g + '-1']; q = [r for k, r in o.items() if r['фаза'] == 'scratch' and k.startswith(HAIKU) and r['программа'] in c['порядок']]; assert len(q) == 4
        v.append(mean3(h, g) / (sum(r['цена'] for r in q) / sum(r['своих строк'] for r in q) * SAVED) / c['строк исходников'])
    return min(v), max(v)


def culprit(job='onion01_cause'):
    """Проверка причины правкой (bench/heir.py, просьбы - review/cause.json): из готового тела убрана одна строка, программы и проигранные стыки запущены заново. Слова таблицы написаны руками; каждое сверяется с ответами запуска и с тем, кто входит в функцию (bench/organs.py)."""
    v = json.load(open(os.path.join(G, job, 'cause.json'))); T = bodies_of(); fixed = {}; joint = {re.search(r'-r(\d)\.', r['прогон'])[1]: r for r in v if r.get('все закрытые')}
    for r in v:
        if r.get('тело') and r.get('правка'): fixed.setdefault(re.search(r'yaml-r(\d)-', r['тело'])[1], {})[r['программа'], r['случай']] = r['тело отвечает как исходная']
    who = lambda turn, name: next((w for f, _, w in T[f'{HAIKU} yaml {turn}']['общие, кто входит'] if f == name), None)
    assert all(fixed['1'].values()) and len(fixed['1']) == 4 and who('1', 'formats/pyyaml_format.py:construct') is None, 'yaml-1'
    assert [k[0] for k, ok in fixed['2'].items() if not ok] == ['shyaml'] and len(fixed['2']) == 4 and sorted(who('2', 'yamlio.py:_construct_ordered_mapping')) == ['cfn-flip', 'shyaml'], 'yaml-2'
    assert set(fixed['3']) == {('cfn-flip', 'merge'), ('yamale', 'merge'), ('yamale', 'dict')} and all(fixed['3'].values()) and sorted(who('3', 'formats/yamlfmt.py:_construct_map')) == ['cfn-flip', 'yamale'], 'yaml-3'
    alone = {(r['программа'], r['случай']): r['тело отвечает как исходная'] for r in v if r.get('с нуля')}; assert [k[0] for k, ok in alone.items() if k[1] == 'merge' and not ok] == ['cfn-flip'], 'с нуля'
    assert all(r['прошло после правки'] == r['закрытых'] for r in joint.values()) and len(joint) == 3
    say = lambda t: f"{joint[t]['задание']}: было {joint[t]['прошло до правки']} случаев из {joint[t]['закрытых']}, стало {joint[t]['прошло после правки']}"
    return '\n'.join(['| тело | убрана строка | что стало с программами | проигранный стык |', '|---|---|---|---|',
        f"| yaml-1 | в функции, в которую входит одна cfn-flip | cfn-flip отвечает как исходная (запущен перевод в JSON; при выводе в YAML, судя по коду, не откажет), остальные три — по-прежнему верно | {say('1')} |",
        f"| yaml-2 | в функции, общей у shyaml и cfn-flip | cfn-flip отвечает как исходная, зато ошибается shyaml | {say('2')} |",
        f"| yaml-3 | та, что отдаёт yamale сборку словаря, написанную под cfn-flip | yamale отвечает как исходная, cfn-flip — по-прежнему верно; остальные две не запускались | {say('3')} |"])


def lean(a): return [100 * a['мера 1 без разбора ключей'][f'{HAIKU} yaml {t}']['мера 1'] for t in (1, 2, 3)]      # доли общих строк трёх тел yaml, без разбора ключей


def spread(a): return '; '.join(f(x, 1) for x in lean(a))


def blur(a, k=3, t=2.776):
    """Полуширина интервала 95 % у разницы средних долей, k тел против k, при разбросе трёх тел пилота; t - квантиль Стьюдента для 2k - 2 = 4 степеней свободы."""
    v = lean(a); m = sum(v) / 3; assert k == 3; return t * math.sqrt(sum((x - m) ** 2 for x in v) / 2 * 2 / k)


def probed(a, job='onion01_merge'):
    """В скольких шагах переваривания yaml модель сама подавала слияние. Проверяет сказанное рядом: где подавала, там готовая программа отвечает как исходная; где программа разошлась - не подавала."""
    T = a['пробовала слияние сама']; v = [r for r in json.load(open(os.path.join(G, job, 'merge.json'))) if r['случай'] == 'merge']; key = lambda r: f"{SONNET if 'sonnet' in r['тело'] else HAIKU} yaml {re.search(r'yaml-r(.)-', r['тело'])[1]}"
    assert len(v) == sum(map(len, T.values())) == 16 and all(r['тело отвечает как исходная'] for r in v if T[key(r)][r['программа']]); return sum(x for t in T.values() for x in t.values()), len(v)


def broken(a):
    """Кого сломала вставка следующей программы: имя и тело."""
    return ', '.join(f"{x['сломана']} в {'yaml' if '-yaml-' in x['шаг'] else 'разные'}-{re.search(r'-r(.)-', x['шаг'])[1]}" for x in a['сломанные соседи']['список'])


def two_dear(rows, h):
    """Какую часть цены письма с нуля у набора разных программ дали jtbl и ydiff."""
    c = {r['программа']: r['цена'] for r in rows if r.get('фаза') == 'scratch' and r['программа'] in h['переваривание']['цепочки']['разные-1']['порядок']}; assert len(c) == 4; return (c['jtbl'] + c['ydiff']) / sum(c.values())


def recounted(job='onion01_an'):
    """Последняя сверка вторым счётом - строкой из журнала задания."""
    a, b = re.findall(r'^сверок (\d+) расхождений (\d+)$', open(os.path.join(G, job, 'log.txt'), encoding='utf-8').read(), re.M)[-1]; return f'{n(int(a))} сверок, расхождений {b}'


def count(x, none, many): return f'{n(x)} {many}' if x else none      # «нет ни одной роли» вместо «ролей 0»


def inherited(a):
    """Пары, которые решил один переходник, а тело проиграло из-за ошибки, унаследованной от тела."""
    return sum(x['решила ветвь'] == 'переходник' and 'унаследована от тела' in x['отчего не решила другая'] for x in a['пары с разным исходом'])


def ends(j):
    """Задания, где переходник решил всё, и задания, где ничего."""
    v = [(x['решено'][0], x['повторов']) for x in j['задания'].values()]; return sum(a == b for a, b in v), sum(a == 0 for a, _ in v)


def gates(**k):
    w, q, pay = rules(**k); own = lambda x: 'платить' if x['платить повторы'] else 'не платить'
    return ('- Ворота по телам. ' + '; '.join(f"{g}: целых пар «задание — тело» {x['целых пар']} из {x['из']}, повторы {own(x)}" for g, x in w.items()) + '.\n'
            f"- Остановка после первого повтора. Решено {q['решено']} из {q['прогонов']} прогонов, обе ветви вместе, полных пар {q['полных пар']}; ответ — «{q['ответ']}».\n- Повторы второй и третий: {', '.join(pay) or 'никому'}.")


def after(job='onion01_after'): return json.load(open(os.path.join(G, job, 'after.json')))      # bench/after.py: счёты, придуманные после данных


def causes(a, names=('переходник', 'тело')):
    """Нерешённые стыки по причинам; у прогона их бывает две."""
    w = a['причины нерешённых']; keys = sorted({k for b in names for k in w[b]}, key=lambda k: (-sum(w[b].get(k, 0) for b in names), k))
    return '\n'.join(['| причина | ' + ' | '.join(BRANCH[b] for b in names) + ' |', '|---|' + '---|' * len(names)] + [f'| {k} | ' + ' | '.join(n(w[b].get(k, 0)) for b in names) + ' |' for k in keys] + ['| **нерешённых прогонов** | ' + ' | '.join(n(a['нерешённых'][b]) for b in names) + ' |'])


def place(a):
    """Во сколько раз меняется работа с каждым следующим местом в цепочке."""
    return '\n'.join(['| программы | строк добавлено | из них в общую библиотеку | цена |', '|---|---|---|---|'] + [f'| {g} | ' + ' | '.join(iv(v[k]) for k in ('строк добавлено', 'строк добавлено в common', 'цена')) + ' |' for g, v in a['место в цепочке'].items()])


def three(h):
    """Haiku на заданиях yaml в трёх обстановках: переходник, своё тело, тело от Sonnet. Прогоны - из полных пар."""
    a, x = h['стыки по наборам']['yaml'], h['стыки на чужом теле']; v = [a['ветви']['переходник'], a['ветви']['тело'], x['ветви']['чужое тело']]; assert x['ветви']['переходник'] == v[0], 'переходник у двух сравнений разный'
    return '\n'.join(['| Haiku, задания Y | переходник | своё тело | тело от Sonnet |', '|---|---|---|---|'] + [f'| {name} | ' + ' | '.join(g(q) for q in v) + ' |' for name, g in (
        ('прогонов', lambda q: n(q['прогонов'])), ('решено', lambda q: n(q['решено'])), ('доля закрытых случаев', lambda q: f(q['доля закрытых'], 3)), ('цена прогона, центов', lambda q: f(100 * q['цена средняя'])), ('цена одного решённого, центов', lambda q: f(100 * q['цена решённого'])), ('вызовов инструментов', lambda q: f(q['вызовов инструментов'], 1)), ('строк добавлено', lambda q: f(q['строк добавлено'], 0)), ('из них в общую библиотеку', lambda q: f(q['строк по местам']['common'][0], 0)))])


SAVED = 1 - 380 / 936      # сколько строк общей перемены сберегает общая библиотека: 2608.29310, способ Naive-Ward (ONION-00/payoff.py)


def mean3(h, g): c = [x['цена'] for k, x in h['переваривание']['цепочки'].items() if k.startswith(g + '-')]; return sum(c) / len(c)      # средняя цена тела набора


def changes(h, g):
    """Прикидка: сколько общих перемен, в размерах исходных программ, вернули бы цену переваривания. Строка перемены стоит как строка стыка переходником, сбережение строк - из чужой работы."""
    c = [x for k, x in h['переваривание']['цепочки'].items() if k.startswith(g + '-')]; line = h['цены']['за тысячу добавленных строк']['стык, переходник'] / 1000
    return sum(x['цена'] for x in c) / len(c) / (line * SAVED) / c[0]['строк исходников']


def measured(way=None, each='все_вместе'):
    """Сколько перемен набрали за три года программы командной строки, в размерах самой программы (ONION-00B): все или общие по коду, широко. each: все программы вместе или по программам."""
    j = json.load(open(os.path.join(G, 'onion00b_analysis', 'summary.json')))['cli']
    return dict(zip(('точка', 'от', 'до'), j['общее'][way]['того же назначения']['размеров_все_вместе'] if way else j['верх']['все'][each]))


def chains(h): return [x['цена'] for x in h['переваривание']['цепочки'].values()]


def far(h, s):
    """Сколько стыков нужно, чтобы тело Sonnet вернулось, если считать цену одного решённого у Haiku: по точке."""
    q, x = h['стыки по наборам']['yaml']['ветви']['переходник'], h['стыки на чужом теле']['ветви']['чужое тело']; assert x['цена решённого'] < q['цена решённого']; return s['переваривание']['цена тела'] / (q['цена решённого'] - x['цена решённого'])


def dearer(j): return sum(v['цена'][1] > v['цена'][0] for v in j['задания'].values())      # на скольких заданиях стык в теле дороже


def near(a, what, model=HAIKU): v = [x for k, x in a['переходники'].items() if k.startswith(model)]; return sum(x[what] for x in v), sum(x['прогонов'] for x in v)


def strayed(program=None):
    """Входы, на которых тело Haiku ответило не так, как исходная программа (bench/heir.py): сами входы или, для программы, число тел."""
    v = [r for r in json.load(open(os.path.join(G, 'onion01_heir', 'heir.json'))) if not r['тело отвечает как исходная']]; assert not any('otherbody' in r['прогон'] for r in v)
    return len({r['прогон'].split('-r')[-1] for r in v if r['программа'] == program}) if program else {(r['программа'], r['случай']) for r in v}


def yaml_shared():
    """Строк чтения и записи YAML, которые стали общими: тела yaml-1, yaml-2, yaml-3 у Haiku. Проверяет то, что сказано рядом словами: во втором и третьем общая функция одна, у Sonnet - ни одной, ни одна не служит всем четырём программам."""
    v = [[(m, who) for name, m, who in r['общие, кто входит'] if 'yaml' in name.split(':')[0]] for k, r in sorted(bodies_of().items()) if ' yaml ' in k]
    assert [len(x) for x in v[1:]] == [1, 1, 0] and all(len(who) < 4 for x in v for _, who in x), v
    return [sum(m for m, _ in x) for x in v[:3]]


def env(folder):
    P = json.load(open(os.path.join(folder, 'pilot.json'))); M = P['модели']; h, s = M.get(HAIKU), M.get(SONNET); C = P['целость']
    spent = {os.path.relpath(p, G): json.load(open(p))['потрачено'] for p in sorted(glob.glob(os.path.join(G, 'onion01_*', '**', 'purse.json'), recursive=True)) if not os.path.relpath(p, G).startswith('onion01_dry')}
    lost = os.path.join(H, 'bench', 'lost.json'); lost = sum(json.load(open(lost)).values()) if os.path.exists(lost) else 0.0
    return dict(P=P, M=M, h=h, s=s, C=C, X=h.get('стыки на чужом теле'), P3=mean3(h, 'yaml'), SJ=(s or {}).get('стыки'), chains=chains, dearer=dearer, strayed=strayed, merges=merges, bills=bills, edges=edges, culprit=culprit, spread=spread, blur=blur, probed=probed, far=far, ends=ends, count=count, inherited=inherited, broken=broken, two_dear=two_dear, recounted=recounted, share_pared=share_pared, yaml_shared=yaml_shared, near=lambda w: near(after(), w), spent=spent, total=sum(spent.values()) + lost, lost=lost, f=f, pc=pc, n=n, iv=iv, usd=usd, branches=branches, tasks=tasks, bodies=bodies, math=math, HAIKU=HAIKU, SONNET=SONNET,
                equal=equal, payback=payback, power=power, places=places, curves=curves, scratch=scratch, per_line=per_line, rows=lambda job: [r for p in sorted(glob.glob(os.path.join(G, job, '**', 'summary.json'), recursive=True)) for r in json.load(open(p))], gap=lambda ph, m=None: ((m or h)['кривые'][ph]), J=(h or s)['стыки'], rules=rules, gates=gates, organs=organs, share_common=share_common, after=after, causes=causes, place=place, three=three, changes=changes, measured=measured, SAVED=SAVED, A=after(), G=G)


def render(t, E):
    def one(m):
        v = eval(m[1], dict(E)); assert not isinstance(v, float), f'число без округления: {m[1]}'; return str(v)
    return re.sub(r'\{\{(.+?)\}\}', one, t, flags=re.S)


if __name__ == '__main__':
    s = render(open(os.path.join(H, 'report.tmpl.md'), encoding='utf-8').read(), env(sys.argv[1]))
    if '--check' in sys.argv: same = open(NAME, encoding='utf-8').read() == s; print('отчёт совпал со сборкой' if same else 'ОТЧЁТ РАСХОДИТСЯ СО СБОРКОЙ'); sys.exit(not same)
    open(NAME, 'w', encoding='utf-8').write(s); print('собран', NAME, len(s), 'знаков')
