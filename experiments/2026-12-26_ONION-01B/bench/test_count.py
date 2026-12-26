"""Проверки на примерах с известным ответом: история (рождение, упаковка, тесты, переименование, имена людей) и наблюдение за строками. Код здесь свой, поэтому исполняется и без контейнера."""
import base64, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import history as Hs, trace as T                               # noqa: E402

n = 0
def same(a, b, what):
    global n
    if a != b: raise SystemExit(f'НЕ СОШЛОСЬ: {what}\n есть {a}\n надо {b}')
    n += 1


def near(a, b, what): same(round(a, 9), round(b, 9), what)


def history():
    with tempfile.TemporaryDirectory() as t:
        env = {'PATH': os.environ['PATH'], 'HOME': t, 'GIT_AUTHOR_NAME': 'Zelda Quux', 'GIT_AUTHOR_EMAIL': 'zelda.q@example.org', 'GIT_COMMITTER_NAME': 'Zelda Quux', 'GIT_COMMITTER_EMAIL': 'zelda.q@example.org', 'GIT_AUTHOR_DATE': '2015-03-01T00:00:00Z', 'GIT_COMMITTER_DATE': '2015-03-01T00:00:00Z'}
        git = lambda *a: subprocess.run(['git', '-C', t + '/r', *a], check=True, capture_output=True, env=env).stdout.decode().strip()

        def commit(files, message, gone=()):
            for f, x in files.items(): os.makedirs(os.path.dirname(f'{t}/r/{f}') or '.', exist_ok=True); open(f'{t}/r/{f}', 'w').write(x)
            for f in gone: git('rm', '-q', f)
            git('add', '-A'); git('commit', '-q', '-m', message)

        os.makedirs(t + '/r'); git('init', '-q', '-b', 'main')
        commit({'README.md': 'hello\n'}, 'only docs'); commit({'a.py': 'def f():\n    return 1\n\n\ndef g():\n    return 2\n'}, 'birth')
        commit({'a.py': 'def f():\n    return 10\n\n\ndef g():\n    return 2\n# by zelda.q@example.org\n'}, 'Fix f, thanks to Bob Smith. See @bob and Zelda Quux\n\nmore\n\nSigned-off-by: Ann Lee <ann@example.org>')
        commit({'setup.py': 'x = 1\n', 'tests/test_a.py': 'def test():\n    pass\n', 'docs/conf.py': 'y = 1\n'}, 'no own code'); git('mv', 'a.py', 'b.py'); commit({}, 'pure rename')
        git('checkout', '-q', '-b', 'side'); commit({'c.py': 'def h():\n\n    return 3\n'}, 'on a side branch'); git('checkout', '-q', 'main'); commit({'b.py': 'def f():\n    return 10\n\n\ndef g():\n    return 2\n'}, 'drop a comment')
        git('merge', '-q', '--no-ff', '-m', 'Merge side', 'side'); subprocess.run(['git', 'clone', '-q', '--bare', t + '/r', t + '/bare'], check=True, env=env)
        d = Hs.program(t + '/bare', git('rev-parse', 'HEAD')[:12]); v = d['перемены']
        same([(r['плюс'], r['минус'], r['рождение']) for r in v if r['сообщение'].startswith(('birth', 'Fix'))], [(4, 0, True), (2, 1, False)], 'рождение и правка')
        same(sorted((r['плюс'], r['минус']) for r in v if not r['рождение']), [(0, 1), (2, 0), (2, 1)], 'перемены без упаковки, тестов, слияния и переименования')
        same((d['коммитов всего'], d['обычных'], d['размер сейчас']), (8, 7, 6), 'коммиты и размер'); blob = json.dumps(d, ensure_ascii=False)
        for word in ('Zelda', 'zelda.q', 'Bob', '@bob', 'Ann Lee', 'example.org'): same(word in blob, False, f'имя осталось: {word}')
        fix = next(r for r in v if r['сообщение'].startswith('Fix')); same(fix['сообщение'].split('\n')[0], 'Fix f, [...]. See [...] and [...]', 'сообщение без имён'); same(fix['функции'][0], 'def f():', 'функция из заголовка куска'); same(fix['файлы'][0]['строки'][:2], ['-    return 1', '+    return 10'], 'строки правки')
        c = Hs.counts(d); same((c['перемен'], c['строк добавлено'], c['рождение, строк']), (3, 4, 4), 'счёт')


def script():
    """Программа без расширения, потом переименована в модуль: рождение - первая версия без расширения, а не переезд. Файл без расширения и без строки запуска Python не код."""
    with tempfile.TemporaryDirectory() as t:
        env = {'PATH': os.environ['PATH'], 'HOME': t, **{f'GIT_{a}_{b}': 'Some Body' if b == 'NAME' else 's@example.org' for a in ('AUTHOR', 'COMMITTER') for b in ('NAME', 'EMAIL')}}; git = lambda *a: subprocess.run(['git', '-C', t + '/r', *a], check=True, capture_output=True, env=env).stdout.decode().strip(); os.makedirs(t + '/r'); git('init', '-q', '-b', 'main')
        def commit(f, x, m): open(f'{t}/r/{f}', 'w').write(x); git('add', '-A'); git('commit', '-q', '-m', m)
        body = 'import os\na = 1\nb = 2\nc = 3\nd = 4\ne = 5\n'; commit('tool', body, 'birth without the first line'); commit('LICENSE', 'text\n', 'licence'); commit('tool', '#!/usr/bin/env python\n' + body, 'first line'); git('mv', 'tool', 'tool.py'); commit('tool.py', '#!/usr/bin/env python\n' + body + 'f = 6\n', 'move and one line')
        subprocess.run(['git', 'clone', '-q', '--bare', t + '/r', t + '/bare'], check=True, env=env); d = Hs.program(t + '/bare', git('rev-parse', 'HEAD')[:12])
        same([(r['плюс'], r['минус'], r['рождение']) for r in d['перемены']], [(6, 0, True), (1, 0, False), (1, 0, False)], 'программа без расширения'); same((d['файлы без расширения'], d['размер сейчас']), (['tool'], 8), 'файлы без расширения')


def lines():
    """Две команды. shared: обе входят в both, но вторая - только в свою ветку; only_a - одна; never - никто; у модуля и класса строки не считаются."""
    lib = 'import os\n\nclass K:\n    z = 1\n    def m(self):\n        return self.z\n\ndef both(x):\n    if x == "a":\n        return "A"\n    y = 1\n    return "B"\n\ndef only_a():\n    def inner():\n        return 5\n    return inner()\n\ndef never():\n    return 0\n'
    files = {'common/__init__.py': '', 'common/lib.py': lib, 'commands/a_x.py': 'import sys\nfrom common import lib\ndef main():\n    lib.only_a()\n    sys.stdout.write(lib.both("a"))\nmain()\n', 'commands/b.py': 'import os\nfrom common import lib\nif os.fork() == 0:\n    lib.K().m()\n    os._exit(0)\nos.wait()\nprint(lib.both("b"), end="")\nraise SystemExit(3)\n'}
    case = lambda i, out, code: {'id': i, 'args': [], 'stdin': None, 'files': {}, 'stdout': base64.b64encode(out.encode()).decode(), 'code': code}
    j = T.body(files, ['a-x', 'b'], {'a-x': [case('1', 'A', 0)], 'b': [case('1', 'B', 3), case('2', 'мимо', 3)]}, local=True)
    f = '/work/body/common/lib.py'; seen = {k: {x[1] for x in v['строки'] if x[0] == f} for k, v in j['команды'].items()}; same(seen, {'a-x': {9, 10, 15, 17, 16}, 'b': {6, 9, 11, 12}}, 'строки каждой команды, вместе с дочерним процессом')
    same({x[0]: x[2] for x in j['функции'][f]}, {5: [6], 8: [9, 10, 11, 12], 14: [15, 17], 15: [16], 19: [20]}, 'исполнимые строки функций'); same([round(j['команды'][k]['верно'], 2) for k in ('a-x', 'b')], [1.0, 0.5], 'доля верных ответов')
    same({x[2] for x in j['команды']['b']['вошла'] if x[0] == f}, {'K.m', 'both'}, 'входы')


def labels():
    """Счёт по меткам на теле из двух файлов: каждое число сосчитано рукой."""
    import count as C
    import texts as T
    files = {'common/a.py': 'def load(x):\n    def inner(y):\n        return y\n    return inner(x)\n\ndef only(x):\n    return x\n\ndef parse_options(argv):\n    return argv\n\ndef never():\n    a = 1\n    return a\n', 'commands/one.py': 'def main():\n    load(); only()\n    return 0\n'}
    a, w = '/work/body/common/a.py', '/work/body/commands/one.py'; fs = T.functions(files); same([(x['id'], x['имя'], x['строк']) for x in fs], [('F001', 'main', 3), ('F002', 'load', 4), ('F003', 'only', 2), ('F004', 'parse_options', 2), ('F005', 'never', 3)], 'список функций')
    same([(x['имя'], x['строк'], x['внешняя']) for x in C.pieces(files)], [('main', 3, 1), ('load', 2, 1), ('inner', 2, 1), ('only', 2, 6), ('parse_options', 2, 9), ('never', 3, 12)], 'куски')
    lab = {'A': {'F001': 'convert', 'F002': 'yaml-in', 'F003': 'cfn', 'F004': 'args', 'F005': 'other: random things'}, 'B': {'F001': 'convert', 'F002': 'yaml-in', 'F003': 'yaml-in', 'F004': 'args', 'F005': 'other'}}
    tr = {'функции': {a: [[1, 'load', [2, 4]], [2, 'load.<locals>.inner', [3]], [6, 'only', [7]], [9, 'parse_options', [10]], [12, 'never', [13, 14]]], w: [[1, 'main', [2, 3]]]}, 'команды': {'shyaml': {'верно': 1.0, 'вошла': [[a, 1, 'load'], [a, 2, 'load.<locals>.inner'], [w, 1, 'main']], 'строки': [[a, 2], [a, 3], [a, 4], [w, 2], [w, 3]]}, 'cfn-flip': {'верно': 0.5, 'вошла': [[a, 1, 'load'], [a, 6, 'only']], 'строки': [[a, 2], [a, 4], [a, 7]]}}}
    b = C.body('x', 'yaml', [], files, lab, tr, []); A, B = (b['читатели'][r]['строго'] for r in 'AB'); near(b['есть сейчас, мера 1'], 2 / 9, 'мера 1'); same(b['есть сейчас, по строкам'], {'исполнимых': 6, 'исполняют две и больше': 2, 'доля': 2 / 6, 'не исполнил никто': 2}, 'по строкам'); same(b['по строкам, всё тело']['исполнимых'], 9, 'по строкам, всё тело')
    for got, need, what in ((A['потолок библиотеки'], 4 / 9, 'потолок библиотеки, А'), (B['потолок библиотеки'], 6 / 9, 'потолок библиотеки, Б'), (A['потолок тела'], 9 / 14, 'потолок тела, А'), (B['потолок тела'], 11 / 14, 'потолок тела, Б'), (A['исчезнет, доля тела'], 2 / 14, 'исчезнет, А'), (B['исчезнет, доля тела'], 4 / 14, 'исчезнет, Б'), (A['исчезнет, доля библиотеки'], 0, 'исчезнет из библиотеки, А'), (B['исчезнет, доля библиотеки'], 2 / 9, 'исчезнет из библиотеки, Б'), (b['читатели между собой']['каппа'], 122 / 150, 'каппа'), (b['читатели между собой']['согласие'], 12 / 14, 'согласие')): near(got, need, what)
    near(C.body('x', 'yaml', [], files, lab, tr, ['a.py:only'])['есть сейчас, мера 1'], 2 / 7, 'ключи из списка пилота')
    more = C.body('x', 'yaml', [], {**files, 'common/b.py': 'def extra():\n    return 1\n'}, {r: {**v, 'F006': 'fail'} for r, v in lab.items()}, {**tr, 'функции': {**tr['функции'], '/work/body/common/b.py': [[1, 'extra', [2]]]}}, ['a.py']); same((more['строк общей библиотеки без разбора ключей'], more['есть сейчас, мера 1']), (2, 0.0), 'файл из списка пилота целиком')
    q = [{'файл': 'cfn_tools/yaml_dumper.py', 'имя': 'f', 'строка': 1, 'строк': 5}, {'файл': 'shyaml.py', 'имя': 'mget', 'строка': 10, 'строк': 3}, {'файл': 'shyaml.py', 'имя': 'die', 'строка': 20, 'строк': 7}]; t = C.truth(q, {('cfn_tools/yaml_dumper.py', 1): 'yaml-out', ('shyaml.py', 10): 'kind', ('shyaml.py', 20): 'fail'}); same((t['строк'], t['верно'], t['мимо']), (8, 5 / 8, [('path -> kind', 3)]), 'правда по файлу')
    files = {'csvtomd/a.py': 'def t():\n    return 1\n', 'jtbl/b.py': 'def u():\n    a = 1\n    return a\n\ndef w():\n    return 2\n', 'restructuredtext_lint/l.py': 'def r():\n    return 4\n', 'ydiff.py': 'def c():\n    return 3\n'}; one = {'F001': 'table', 'F002': 'table', 'F003': 'fit', 'F004': 'rst', 'F005': 'colour'}
    std, tab = ['/usr/local/lib/python3.13/json/x.py', 1, 'f', 10], ['/usr/local/lib/python3.13/site-packages/tabulate/t.py', 5, 'g', 20]; run = ['/usr/local/lib/python3.13/runpy.py', 1, 'r', 99]; lib = {'csvtomd': [std, run], 'jtbl': [std, tab, run], 'ydiff': [tab, run], 'rst-lint': [['/usr/local/lib/python3.13/json/x.py', 7, 'h', 4]]}
    o = C.origins('разные', files, {'A': one, 'B': one}, {p: {'команды': {p: {'библиотеки': v}}} for p, v in lib.items()}); s = o['читатели']['A']['строго']; near(s['строк с общим делом'], 7 / 11, 'исходные, общее дело'); near(s['исчезнет, доля'], 2 / 11, 'исходные, исчезнет'); same(s['по программам'], {'csvtomd': 1.0, 'jtbl': 1.0, 'ydiff': 0.0, 'rst-lint': 0.0}, 'исходные по программам')
    same(o['библиотеки'], {'стандартная': {'строк': 14, 'работают на две и больше': 10}, 'сторонние': {'строк': 20, 'работают на две и больше': 20}}, 'библиотеки'); side = lambda x: {'строго': {'потолок библиотеки': x}}
    same({k: round(v, 6) for k, v in C.rule({'haiku-yaml-r1': {'есть сейчас, мера 1': .1, 'читатели': {'A': side(.3), 'B': side(.4)}}, 'haiku-yaml-r2': {'есть сейчас, мера 1': .2, 'читатели': {'A': side(.1), 'B': side(.4)}}, 'sonnet-yaml-r1': {'есть сейчас, мера 1': .9, 'читатели': {'A': side(.9), 'B': side(.9)}}}).items()}, {'тел': 2, 'потолок': .2, 'есть сейчас': .15, 'разница, пунктов': 5.0, 'тратить': False}, 'правило')


def needs():
    """Счёт перемен: объём, доли нужд, широкий край, строгие группы, чутьё поиска. Числа сосчитаны рукой."""
    import needs as N
    ix = {'C001': ['yaml', 'shyaml', 1, 'x', 100, 5], 'C002': ['yaml', 'remarshal', 1, 'x', 50, 0], 'C003': ['yaml', 'yamale', 2, 'x', 0, 9], 'C501': ['разные', 'ydiff', 1, 'x', 10, 0], 'C502': ['разные', 'jtbl', 1, 'x', 30, 0]}; one = lambda c, n='need', s=100: {'code': c, 'need': n, 'share': s}
    a = {'C001': [one('yaml-in', 'read many', 60), one('style', 'tidy', 40)], 'C002': [one('toml', 'toml dates')], 'C003': [one('check')], 'C501': [one('diff-in', 'hunks')], 'C502': [one('table', 'wide')]}; b = {**a, 'C001': [one('path', 'keys', 50), one('args', 'flag', 50)], 'C002': [one('yaml-in', 'read many docs')]}; src = 3764
    e = N.edge(a, ix, 'yaml'); same((e['строк'], e['размер исходников'], e['уход, доля']), (150.0, src, 40 / 150), 'объём и уход'); near(e['широко, таблица строго']['доля'], 60 / 150, 'широко, строгая таблица'); near(e['широко, таблица щедро']['в размерах'], 60 / src, 'широко в размерах')
    e = N.edge(b, ix, 'yaml'); near(e['широко, таблица строго']['доля'], 100 / 150, 'широко, Б строго'); near(e['широко, таблица щедро']['доля'], 1, 'широко, Б щедро'); near(e['широко, таблица строго']['без args, доля'], 50 / 150, 'широко, Б без args')
    same(N.main_code([one('read', s=40), one('write', s=60)]), 'write', 'главный код'); near(N.agree(a, b, ix, 'yaml')['согласие'], 0, 'согласие по главному коду'); near(N.agree(a, b, ix, 'разные')['согласие'], 1, 'согласие, второй набор'); same(N.entries(a, ix, 'yaml'), [('C001.1', 'shyaml', 'yaml-in', 'read many'), ('C002.1', 'remarshal', 'toml', 'toml dates'), ('C003.1', 'yamale', 'check', 'need')], 'нужды без ухода')
    key = {'N001': ['C001.1', 'shyaml', 'yaml-in'], 'N002': ['C002.1', 'remarshal', 'toml'], 'N003': ['пересказ C001.1', 'yamale', 'yaml-in'], 'N004': ['чужая C501.1', 'yamale', 'diff-in'], 'N005': ['C003.1', 'yamale', 'check']}
    s = N.strict([['N001', 'N002'], ['N001', 'N003'], ['N005', 'N004']], key, a, ix, 'yaml'); same((s['нужд'], s['строк']), (2, 110.0), 'строгие группы'); near(s['доля'], 110 / 150, 'строго, доля'); same(N.nose([['N001', 'N003'], ['N005', 'N004']], key), {'пересказов': 1, 'найдено': 1, 'чужих': 1, 'чужих в группах': 1}, 'чутьё'); same(N.nose([['N001'], ['N003']], key)['найдено'], 0, 'чутьё, порознь')
    with tempfile.TemporaryDirectory() as t:                     # приговоры проверяющего: группа устояла, если после него остались две программы
        for d in ('groups', 'verify'): os.mkdir(f'{t}/{d}')
        put = lambda f, x: json.dump(x, open(f'{t}/{f}', 'w')); put('groups/key.json', {'A-yaml': key}); put('verify/key.json', {'A-yaml': {'G01': ['группа', ['N001', 'N002', 'N004']], 'G02': ['обманка', ['N001', 'N005']], 'G03': ['группа', ['N002', 'N005']]}})
        say = lambda *h: {'holds': list(h[0]), 'unsure': list(h[1]) if len(h) > 1 else [], 'why': ''}; put('verify/A-yaml.json', {'G01': say(['N001', 'N002', 'N004']), 'G02': say(['N001', 'N005']), 'G03': say(['N002'], ['N005'])}); v = N.verdicts('A-yaml', 'yaml', 'A', {'A': a}, ix, t)
        same((v['групп'], v['устояло групп'], v['обманок'], v['обманок устояло'], v['чужих нужд в группах'], v['чужих устояло']), (2, 1, 1, 1, 1, 1), 'приговоры'); same((v['низ']['нужд'], v['низ']['строк'], v['верх']['нужд'], v['верх']['строк']), (2, 110.0, 3, 110.0), 'приговоры, доли')
        put('verify/A-yaml.json', {'G01': say(['N001']), 'G02': say([]), 'G03': say([], ['N002', 'N005'])}); v = N.verdicts('A-yaml', 'yaml', 'A', {'A': a}, ix, t); same((v['устояло групп'], v['обманок устояло'], v['чужих устояло'], v['низ']['строк'], v['верх']['строк']), (0, 0, 0, 0, 50.0), 'приговоры, отказ')


if __name__ == '__main__': history(); script(); lines(); labels(); needs(); print('проверок прошло', n)
