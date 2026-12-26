"""ONION-06: отчёт. Числа - из вывода прогонов в шаблон report.tmpl.md; имя в фигурных скобках без значения - ошибка. report.py [--check]"""
import json, os, re, statistics as st, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, '..', '..', 'gha_out')
ru = lambda x, d=1: f'{x:.{d}f}'.replace('.', ',').replace('-', '−'); pc = lambda x, d=1: ru(100 * x, d); big = lambda x: f'{round(x):,}'.replace(',', ' '); mln = lambda x: ru(x / 1e6)
read = lambda *p: open(os.path.join(OUT, *p)).read(); tsv = lambda *p: [l.split('\t') for l in read(*p).splitlines() if l]


def table(head, rows): return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(str(x) for x in r) + ' |' for r in rows])


def values():
    V = {}; R = json.loads(read('onion06_floors', 'floors.json')); W = json.loads(read('onion06_versions', 'versions.json')); N = json.loads(read('onion05_count', 'count.json')); A = json.load(open(os.path.join(HERE, '..', '2026-12-26_ONION-05', 'results', 'analysis.json')))
    # этажи
    F = R['этажи']; name = {'пакеты': 'сторонние пакеты', 'библиотека': 'библиотека издателя', 'клоны': 'свой код 22 клонов'}
    V['т_этажи'] = table(['что сворачиваем', 'строк, млн', 'внутри файла', 'внутри пакета', 'внутри программы', 'внутри набора', 'вместе с другими наборами'], [[name[s], mln(F[s]['строк']), *(pc(F[s]['остаток'][x][0] / F[s]['слов']) for x in ('файл', 'пакет', 'программа', 'набор')), pc(F['всё вместе'][s][0] / F[s]['слов'])] for s in name])
    for m, i in (('10', 0), ('20', 1), ('50', 2)):
        p = F['пакеты']; V[f'между_{m}'] = pc((p['остаток']['пакет'][i] - p['остаток']['набор'][i]) / p['слов'])
        steps = [1 - p['остаток']['файл'][i] / p['слов'], (p['остаток']['файл'][i] - p['остаток']['пакет'][i]) / p['слов'], (p['остаток']['пакет'][i] - p['остаток']['набор'][i]) / p['слов']]; V[f'снял_файл_{m}'], V[f'снял_пакет_{m}'], _ = map(pc, steps)
        c = F['клоны']; V[f'клоны_между_{m}'] = pc((c['остаток']['программа'][i] - c['остаток']['набор'][i]) / c['слов']); V[f'клоны_с_базой_{m}'] = pc((c['остаток']['набор'][i] - F['всё вместе']['клоны'][i]) / c['слов'])
    for t, k in (('п', 'пакеты'), ('к', 'клоны'), ('б', 'библиотека')):
        o = F[k]['остаток']; seq = [F[k]['слов'], o['файл'][0], o['пакет'][0], o['программа'][0], o['набор'][0], F['всё вместе'][k][0]]
        for x, a, b in zip(('файл', 'пакет', 'программа', 'набор', 'всё'), seq, seq[1:]): V[f'снял_{t}_{x}'] = pc((a - b) / seq[0])
    V['пакетов'] = big(F['пакеты']['пакетов']); V['пакетов_строк'] = mln(F['пакеты']['строк']); D = R['удвоения']; k = len(D['пакеты']['10']['рост']); parts = [f'1/{2 ** (k - i)} → {"всё" if i == k - 1 else "1/" + str(2 ** (k - i - 1))}' for i in range(k)]
    V['т_удвоения_план'] = table(['что складываем в базу', *parts], [[name[s], *(pc(x) for x in D[s]['10']['сбережение'])] for s in name]); q = R['вывод']; V['слово_между'] = q['слово']; V['слово_фрактал'] = q['фрактал']; s = q['сбережение_на_удвоение']; V['на_удвоение'] = f'{pc(min(s))}–{pc(max(s))}'; V['на_удвоение_среднее'] = pc(sum(s) / len(s))
    H2 = json.loads(read('onion06_halves', 'halves.json')); H = json.loads(read('onion06_halves_even', 'halves.json')) if os.path.exists(os.path.join(OUT, 'onion06_halves_even', 'halves.json')) else H2; k = len(H['пакеты']['10']['сбережение']); up = lambda v: all(a < b for a, b in zip(v[-4:], v[-3:])); V['фраза'] = all(up(H[x]['10']['сбережение']) for x in name); V['второй_слово'] = H2['пакеты']['10']['слово']; V['второй_первое'], V['второй_последнее'] = (pc(H2['пакеты']['10']['сбережение'][i]) for i in (0, -1))
    V['осталось_слов'] = '–'.join(pc(f([H[x]['слов'] / H[x].get('слов_до_отбора', H[x]['слов']) for x in name]), 0) for f in (min, max)); V['меньшая_куча'] = pc(min(q[1] for x in name for q in H[x].get('меньшая_куча', [[0, 0]])[-4:]), 0); cell = lambda v, i: f"{pc(v['сбережение'][i], 2)} ± {pc(v['ошибка_среднего'][i], 2)}"; V['_удвоения'] = H
    V['т_удвоения'] = table(['база выросла вдвое, доля набора', *name.values()], [[f'с 1/{2 ** (k - i)} до {"всего набора" if i == k - 1 else "1/" + str(2 ** (k - i - 1))}', *(cell(H[s]['10'], i) for s in name)] for i in range(k)]); V['порядков'] = 16
    for t, x in (('п', 'пакеты'), ('к', 'клоны'), ('б', 'библиотека')): v = H[x]['10']['сбережение']; V[f'уд_{t}_первое'], V[f'уд_{t}_последнее'], V[f'уд_{t}_слово'], V[f'уд_{t}_четыре'] = pc(v[0]), pc(v[-1]), H[x]['10']['слово'], ru(max(v[-4:]) / min(v[-4:])); V[f'уд_{t}_20'], V[f'уд_{t}_50'] = (pc(H[x][m]['сбережение'][-1]) for m in ('20', '50'))
    g = [(H[x]['10']['сбережение'][-1] / H[x]['10']['сбережение'][-4]) ** (1 / 3) for x in name]; V['рост_на_удвоение'] = ru(min(g), 2) if pc(min(g)) == pc(max(g)) else f'{ru(min(g), 2)}–{ru(max(g), 2)}'; words = {H[x]['10']['слово'] for x in name}; V['слово_удвоений'] = ' / '.join(sorted(words)); v = H['пакеты']['10']['сбережение']; V['уд_п_четвёртое'] = pc(v[-4]); e = [max(H[x]['10']['сбережение'][-4:]) / min(H[x]['10']['сбережение'][-4:]) for x in name]; V['крайние'] = f'{ru(min(e), 2)}–{ru(max(e), 2)}'; V['уд_к_четвёртое'] = pc(H['клоны']['10']['сбережение'][-4])
    # удвоения негодны (DEVIATIONS.md, п. 5): модель, последнее удвоение, база издателя по датам, два набора разного происхождения
    Z0 = json.loads(read('onion06_closed', 'closed.json')); flat = lambda x: f'{pc(min(x))}–{pc(max(x))}'; V.update(остаток_поровну=flat(Z0['остаток по порядку']['удвоения сберегают поровну']), остаток_сами=flat(Z0['остаток по порядку']['каждый сам по себе']))
    assert max(Z0['сам по себе, по порядку']) == 0; M = Z0['миры']['0.2']; V.update(модель_порядок=f"{pc(min(M['по_порядку']))}–{pc(max(M['по_порядку']))}", модель_от=pc(M['случайно'][0]), модель_до=pc(M['случайно'][-1]), модель_удвоений=len(M['случайно']))
    V['т_последнее'] = table(['куски', *name.values()], [[f'от {m} слов', *(pc(H[x][m]['сбережение'][-1]) for x in name)] for m in ('10', '20', '50')])
    size = lambda X, j: sum(v['с базой'][j]['осталось'] + 3 * (v['с базой'][j]['ссылок_своих'] + v['с базой'][j]['ссылок_чужих']) for v in X.values()); words = lambda X: sum(v['слов'] for v in X.values()); now = N['архив']['клоны с библиотекой']; past = next(iter(json.loads(read('onion05_time', 'dates.json')).values()))['архив']
    V.update(база_была=ru(words(past) / 1e6), база_стала=ru(words(now) / 1e6), база_во=ru(words(now) / words(past)), база_осталось_было=pc(size(past, '10') / words(past)), база_осталось_стало=pc(size(now, '10') / words(now)), пакетов_из_git=R['версии']['пакетов_из_git'])
    for i, m in enumerate(('10', '20', '50')): V[f'разные_{m}'] = pc(1 - sum(F['всё вместе'][x][i] for x in name) / (F['пакеты']['остаток']['набор'][i] + size(now, m)), 2 if m != '10' else 1)
    # зависимости
    G = R['зависимости']; V['названо'] = big(st.median(v['названо'] for v in G.values())); V['приехало'] = big(st.median(v['приехало'] for v in G.values())); V['названо_доля'] = pc(st.median(v['названо'] / v['приехало'] for v in G.values()), 0); V['шагов'] = max(int(k) for v in G.values() for k in v['по_шагам']); V['нужны_двум'] = pc(st.median(v['нужны_двум_пакетам'] / v['приехало'] for v in G.values()), 0)
    # цепочка: одни и те же 22 программы, этаж за этажом
    n = N['целые программы']['наборы']['клоны']; Z = N['размеры']; revs = len({x for v in N['целые программы']['ревизии'].values() for x in v.get('storytold/craft-libs', [])}); parts = ('своё', 'библиотека', 'другие программы издателя', 'пакеты'); left = lambda s: F['всё вместе'][s][0] / F[s]['слов']
    a, b = ({x: n[x][y] for x in parts} for y in ('врозь', 'один_раз')); c = {**b, 'библиотека': Z['craft-libs']['строк'] + Z['craft-ai-integrations']['строк']}; extra = W['строк_всех_выпусков'] - W['строк_новейших']; d = {**c, 'пакеты': c['пакеты'] - extra}; git = b['пакеты'] - W['строк_всех_выпусков']
    e = {**d, 'своё': d['своё'] * left('клоны'), 'библиотека': d['библиотека'] * left('библиотека'), 'пакеты': git + W['строк_новейших'] * left('пакеты')}; steps = [('каждая носит всё своё', a), ('каждый пакет один раз', b), ('одна ревизия библиотеки', c), ('один выпуск на пакет', d), ('повторы — ссылками', e)]; sums = [sum(x.values()) for _, x in steps]; V['_шаги'] = steps
    V['т_цепочка'] = table(['этаж', 'строк, млн', 'меньше исходного, раз'], [[t, mln(x), ru(sums[0] / x) if i else '1'] for i, (t, x) in enumerate(zip(('каждая программа носит всё своё', 'каждый пакет и каждая ревизия хранятся один раз', f'одна ревизия библиотеки издателя вместо {revs} †', 'один выпуск на пакет, самый новый †', 'повторы от 10 слов заменены ссылками †'), sums))])
    V.update(было_млн=mln(sums[0]), пакет_раз_млн=mln(sums[1]), пакет_раз_во=ru(sums[0] / sums[1]), новое_во=ru(sums[1] / sums[-1]), стало_млн=mln(sums[-1]), стало_во=ru(sums[0] / sums[-1], 0), из_git_млн=mln(git), выпусков=big(W['выпусков']), имён=big(W['имён']), имён_с_двумя=big(W['имён_с_двумя_выпусками']), лишних_млн=mln(extra), ревизий=revs, порядок_во=ru(sums[0] / sums[3]), порядок_млн=mln(sums[3]), повторы_снимают=pc(1 - sums[4] / sums[3], 0))
    # Rattle
    code = lambda t, skip: [l for l in t.splitlines() if l.strip() and not l.strip().startswith(skip) and l != '}']; own = lambda *p: open(os.path.join(HERE, *p)).read()
    V['строк_функций'] = len(code(own('originals', 'originals.rs').split('fn main()')[0], ('//', 'mod '))); V['строк_доказательств'] = sum(len(code(own('equal', 'src', m + '.antt'), ('--', 'from '))) for m in ('Ids', 'Numbers', 'Roman'))
    if os.path.exists(os.path.join(OUT, 'onion06_points', 'points.tsv')): Q = {x[0]: x for x in tsv('onion06_points', 'points.tsv')}; V['сверка'] = all(Q[m][2] == '0' for m in ('Ids', 'Numbers', 'Roman')) and all(Q[m + 'Broken'][2] == '1' for m in ('Ids', 'Numbers', 'Roman')); V['входов'] = big(sum(map(int, re.findall(r'(?:строк|входов|чисел) (\d+)', read('onion06_points', 'points.txt')))))
    E = {x[0]: x for x in tsv('onion06_equal', 'equal.tsv')}; V['отвергнуто'] = sum(E[x][2] == '1' for x in E if x.startswith('broken_')); V['принято'] = sum(E[x][2] == '0' for x in E if not x.startswith('broken_'))
    P = tsv('onion06_programs', 'programs.tsv') if os.path.exists(os.path.join(OUT, 'onion06_programs', 'programs.tsv')) else []; want = dict(vector='40', vector_own='40', anim='7', anim_own='7', compare='194', compare_broken='от 1 до 100'); good = lambda a, w: a == w if w.isdigit() else a.isdigit() and 1 <= int(a) <= 100; right = sum(p[1] == '0' and good(p[5], want[p[0]]) for p in P); V['программы'] = f"{'Да: ' if right == len(want) else 'Не вся проба: '}{right} из {len(want)} собрались и ответили, как должны" if P else 'Ещё неизвестно: на день отчёта шесть программ собираются'; V['т_программы'] = 'На день отчёта программы ещё собираются; таблица появится здесь.' if not P else table(['программа', 'собралась', 'минут', 'размер, байт', 'ждали', 'ответила'], [[p[0], 'да' if p[1] == '0' else f'нет (код {p[1]})', ru(int(p[2]) / 60, 0), big(int(p[3])) if p[3] != '-' else '—', want[p[0]], p[5] if p[5] != '-' else '—'] for p in P])
    # ожидания
    zero = lambda x: E[x][2] == '0'; ans = {p[0]: p[5] for p in P}; q10 = F['пакеты']; w = q10['слов']; f10 = [w - q10['остаток']['файл'][0], q10['остаток']['файл'][0] - q10['остаток']['пакет'][0], q10['остаток']['пакет'][0] - q10['остаток']['набор'][0]]; log = os.path.join(OUT, 'rattle_compiler', 'log.txt'); full = os.path.exists(log) and any(x in open(log).read() for x in ('ступень 3 готова', 'компилятор уже собран'))
    rows = [('имя дополнения: два способа доказанно одинаковы', .93, zero('Ids')), ('числа из байтов: три функции — один эталон с параметрами', .9, zero('Numbers')), ('римские числа: равны до 50 000 и доказанно различны на 50 001', .93, zero('Roman')), ('все три испорченных утверждения отвергнуты', .95, V['отвергнуто'] == 3), ('программы коротким путём собрались и ответили 40 и 7', .65, (ans.get('vector') == '40' and ans.get('anim') == '7') if {'vector', 'anim'} <= set(ans) else None), ('полный компилятор собран на бесплатных машинах до конца 28.12.2026', .5, True if full else None),
            ('выигрыш между библиотеками — от 3 до 10 %', .55, .03 <= q['выигрыш_между_библиотеками'] < .10), ('больше всего слов снимает самый нижний этаж, файл', .7, f10[0] == max(f10)), ('ответ о фрактале — «одинаково на каждом удвоении»', .4, q['фрактал'].startswith('одинаково')), ('программа сама называет меньше 15 % приехавших пакетов, медиана', .7, st.median(q['назвала_сама']) < .15),
            ('второй счёт удвоений: у пакетов «одинаково на каждом удвоении» †', .65, H2['пакеты']['10']['слово'].startswith('одинаково')), ('второй счёт: среднее сбережение у пакетов на последних четырёх удвоениях от 1 до 4 % †', .7, .01 <= sum(H2['пакеты']['10']['сбережение'][-4:]) / 4 <= .04), ('второй счёт: у кода клонов сбережение растёт †', .75, H2['клоны']['10']['сбережение'][-1] > H2['клоны']['10']['сбережение'][-4]), ('мои записи функций совпадут с настоящими на всех входах †', .93, V.get('сверка')), ('третий счёт: каждое из последних четырёх удвоений сберегает больше прежнего у всех трёх наборов †', .8, V['фраза'] if H is not H2 else None), ('третий счёт: у пакетов «с ростом базы сильнее» †', .5, H['пакеты']['10']['слово'].startswith('с ростом базы сильнее') if H is not H2 else None)]
    V['т_ожидания'] = table(['ожидание', 'вероятность', 'исход'], [[a, ru(b, 2), 'ещё не известно' if c is None else 'сбылось' if c else 'нет'] for a, b, c in rows]); V['сбылось'] = sum(c is True for *_, c in rows); V['решено'] = sum(c is not None for *_, c in rows)
    return V


def figure(V):
    """Рисунок: те же программы этаж за этажом; код рисунка - из ONION-05"""
    sys.path.insert(0, os.path.join(HERE, '..', '2026-12-26_ONION-05', 'bench')); import figure as G
    return G.svg(V['_шаги'], f"Одни и те же 22 программы: от {V['было_млн']} до {V['стало_млн']} млн строк", 'сколько строк надо хранить, если складывать этаж за этажом; последние три шага — расчёт, а не постройка', step=20.0) + '\n'


def main(check=False):
    V = values(); text = open(os.path.join(HERE, 'report.tmpl.md')).read(); lost = sorted({m for m in re.findall(r'\{(\w+)\}', text) if m not in V})
    if lost: sys.exit(f'нет значений {lost}')
    new = re.sub(r'\{(\w+)\}', lambda m: str(V[m[1]]), text); f = os.path.join(HERE, 'REPORT.md')
    g = os.path.join(HERE, 'figures', 'floors.svg')
    if check: ok = open(f).read() == new and open(g).read() == figure(V); print('REPORT.md и рисунок', 'совпали с файлами' if ok else 'РАЗОШЛИСЬ С ФАЙЛАМИ'); sys.exit(not ok)
    os.makedirs(os.path.dirname(g), exist_ok=True); open(f, 'w').write(new); open(g, 'w').write(figure(V)); print('вставлено', len(re.findall(r'\{\w+\}', text)))


if __name__ == '__main__': main('--check' in sys.argv)
