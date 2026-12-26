"""Проверки счётов после данных (after.py) на выдуманных текстах с известным ответом. Запуск: python3 test_after.py"""
import math

import after as A

n = 0


def eq(a, b, what):
    global n
    assert a == b, (what, a, b); n += 1


g = lambda text: A.leans({'x.py': text}, {'yamale', 'restructuredtext_lint'}); own = 'подменяет чужое на лету'
eq(g('from yamale.schema.schema import Schema\nSchema._validate = f\n')[own], True, 'присваивание методу взятого класса')
eq(g('import yamale.schema.schema as ys\nys.Schema._validate = f\n')[own], True, 'то же через другое имя модуля')
eq(g('from restructuredtext_lint.lint import lint\ndef parse_patch(x): pass\nparse_patch(1)\nargs.x = 1\nimport sys\nsys.argv = 1\n')[own], False, 'parse_patch и sys.argv - не подмена (ложное срабатывание первой редакции)')
eq(g('import yamale\nsetattr(yamale, "a", 1)\n')[own], True, 'setattr')
eq(g('import subprocess\nsubprocess.run(["yamale"])\n'), {'берёт модули программ': False, 'зовёт команды процессом': True, own: False}, 'только команды')
eq(g('import yamale\n')['берёт модули программ'], True, 'модуль программы')
eq([A.silent(w, 'usage: x [-p] --indent N, int()') for w in ('-p', '--indent', '--indent-json', '-if', 'int(', 'String(')], [False, False, True, True, False, True], 'слово справки - отдельное слово')
eq(round(A.slope([(1, 2 * math.e ** .1), (2, 2 * math.e ** .2), (4, 2 * math.e ** .4)]), 9), .1, 'наклон логарифма')
run = lambda *shots: {'снимки': [{'файлы': f, 'открытые': o, 'закрытые': c} for f, o, c in shots]}
eq(A.first([(run(({}, [0, 0], [0, 0]), ({'m': ''}, [1, 0], [1, 1])), 'm'), (run(({'m': ''}, [1, 1], [1, 0]),), 'm')]), {'прогонов': 2, 'первая проверка без кода': 1, 'открытые': .75, 'закрытые': .75, 'все открытые сразу': 1, 'с написанным кодом': 2}, 'первая проверка написанного кода')
eq(A.foreign({'a.py': 'import json, yaml.nodes\nfrom ruamel.yaml import YAML\nfrom . import x\nfrom common.io import y\n', 'b.py': 'import common.cli\n'}, {'common'}), ['ruamel', 'yaml'], 'чужие библиотеки: без стандартных, своих и относительных')
eq([bool(A.original(q)) for v in A.SETS.values() for q in v], [True] * 8, 'тексты всех исходных программ нашлись')
print('проверок пройдено:', n)
