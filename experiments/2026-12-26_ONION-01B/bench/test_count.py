"""Проверки на примерах с известным ответом: история (рождение, упаковка, тесты, переименование, имена людей) и наблюдение за строками. Код здесь свой, поэтому исполняется и без контейнера."""
import base64, json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import history as Hs, trace as T                               # noqa: E402

n = 0
def same(a, b, what):
    global n
    if a != b: raise SystemExit(f'НЕ СОШЛОСЬ: {what}\n есть {a}\n надо {b}')
    n += 1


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


if __name__ == '__main__': history(); script(); lines(); print('проверок прошло', n)
