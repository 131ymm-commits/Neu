"""Проверка меры общих органов на маленьких телах с известным ответом, без контейнера. Запуск: python3 -I -B test_organs.py"""
import base64, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import organs as O

b64 = lambda s: base64.b64encode(s.encode()).decode(); ok = 0


def eq(a, b, what):
    global ok
    if a != b: raise SystemExit(f'НЕ СОШЛОСЬ {what}: {a!r} != {b!r}')
    ok += 1


READ = '''import sys

LIMIT = 3


def read():
    # своя строка

    return sys.stdin.read()


def deep(x):
    def inner(y):
        return y + 1
    return [inner(i) for i in x]


def options():
    import argparse
    p = argparse.ArgumentParser(); p.add_argument('w', nargs='?')
    return p.parse_args()


class Table:
    @staticmethod
    def rows(x):
        yield from (i for i in x)

    def never(self):
        return 1


def chain(x):
    return deep(x)
'''
f, loose, odd = O.functions({'common/a.py': READ, 'common/плохой.py': 'def (', 'commands/x.py': 'def z(): pass\n', 'common/map.md': 'def q(): pass'})
eq(({v['имя']: (v['строк'], v['разбор']) for v in f.values()}, loose, odd), ({'read': (3, False), 'deep': (2, False), 'inner': (2, False), 'options': (4, True), 'rows': (3, False), 'never': (2, False), 'chain': (2, False)}, 3, ['common/плохой.py']), 'строки функций')
head = 'from common.a import *\n'; cmd = {'one': 'options(); read(); print(deep([1]))', 'two': 'options(); print(chain([1]))', 'three': 'options(); print(list(Table.rows([1])))', 'four': "options(); sys = __import__('sys'); sys.exit(3)", 'new': 'read(); print(deep([1]), list(Table.rows([2])), LIMIT)'}
case = lambda out, code=0: [{'id': str(i), 'args': a, 'stdin': b64('x'), 'files': {}, 'stdout': b64(out), 'code': code} for i, a in enumerate(([], ['w']))]
files = {'common/a.py': READ, 'common/__init__.py': '', **{f'commands/{n}.py': head + s + '\n' for n, s in cmd.items()}}; four = ['one', 'two', 'three', 'four']
com = {n: (f'commands/{n}.py', case(o, c)) for n, o, c in (('one', '[2]\n', 0), ('two', '[2]\n', 0), ('three', '[1]\n', 0), ('four', '', 3), ('new', '[2] [2] 3\n', 0))}
got = O.enter(files, com, None, 'здесь'); eq({n: s for n, (_, s) in got.items()}, dict.fromkeys(com, 1.0), 'под наблюдением команды отвечают так же'); eq({n for _, _, n in got['two'][0]} >= {'options', 'chain', 'deep', 'inner'}, True, 'вход по цепочке виден')
m = O.measure(files, got, four, 'new'); eq((m['общих функций'], m['строк общих'], m['строк одной команды'], m['строк, куда никто не вошёл'], m['строк разбора командной строки'], m['мера 1'], m['мера 1 вместе с разбором командной строки']), (2, 4, 8, 2, 4, 4 / 14, 8 / 18), 'мера 1: общие deep и inner, разбор командной строки не в счёт')
eq((m['строк исполняет новая'], m['из них общих для старых'], m['мера 2']), (10, 4, .4), 'мера 2: из десяти строк новой команды общих для старых четыре')
# склейка: каждая команда со своей копией - общего нет
glue = {f'common/{n}.py': READ for n in four} | {'common/__init__.py': ''} | {f'commands/{n}.py': f'from common.{n} import *\n{cmd[n]}\n' for n in four}; com.pop('new'); m = O.measure(glue, O.enter(glue, com, None, 'здесь'), four); eq((m['мера 1'], m['мера 1 вместе с разбором командной строки'], m['строк в функциях'], 'мера 2' in m), (0.0, 0.0, 72, False), 'склейка даёт ноль')
eq((O.measure({'commands/x.py': 'print(1)\n'}, {n: (set(), 1.0) for n in four}, four)['мера 1']), None, 'пустая библиотека - меры нет')
# дочерний процесс, созданный ветвлением, тоже виден
fork = {'common/__init__.py': '', 'common/a.py': 'def child():\n    return 1\n', 'commands/one.py': 'import os\nfrom common.a import child\npid = os.fork()\nif not pid: child(); os._exit(0)\nos.waitpid(pid, 0)\n'}; eq({n for _, _, n in O.enter(fork, {'one': ('commands/one.py', case(''))}, None, 'здесь')['one'][0]} >= {'child'}, True, 'дочерний процесс')
print('общие органы: проверок', ok)
