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
one = {'id': 'x', 'модель': 'claude-haiku-5-5', 'цена': (100 * .1 + 1000 * .125 + 10000 * .01 + 2000 * .5) / 1e6, 'токены': {'input_tokens': 100, 'cache_creation_input_tokens': 1000, 'cache_read_input_tokens': 10000, 'output_tokens': 2000}, 'код': {'m': 'abcd'}, 'прогон': {'переписка': [{'role': 'user', 'content': 'не в счёт'}, {'role': 'assistant', 'content': [{'type': 'thinking', 'thinking': ''}, {'type': 'text', 'text': 'раз'}, {'type': 'tool_use', 'input': {'command': 'ls', 'x': ['ab', 1]}}]}]}}
eq({k: round(v, 6) for k, v in A.bill([(one, 'm')]).items()}, {'прогонов': 1, 'выход': .1, 'запись кеша': .0125, 'чтение кеша': .01, 'вход': .001, 'токенов на входе': 11100, 'знаков в новой команде': 4, 'видимый вывод, знаков': 7}, 'цена по частям')
try: A.bill([({**one, 'цена': one['цена'] * 1.1}, 'm')]); raise SystemExit('подменённую цену не заметил')
except AssertionError: n += 1
R = lambda c, ok: {'цена': c, 'решено': ok}; q = A.apart({'a': [R(1, True), R(3, False)], 'b': [R(2, True)]}, {'a': [R(1, True)], 'b': [R(1, True)]}); eq((q['решено']['точка'], round(q['цена, во сколько раз']['точка'], 9), q['дешевле на заданиях']), (.25, .5, 2), 'две обстановки')
rows = [('D', 'т', False, {'1'}), ('D', 'т', False, {'1', '2'}), ('D', 'т', True, set()), ('D', 'п', False, set())]; eq((A.spared(rows, {}), A.spared(rows, {'D': {'1'}}), A.spared(rows, {'D': {'1', '2'}})), ({'т': 1, 'п': 0}, {'т': 2, 'п': 0}, {'т': 3, 'п': 0}), 'случаи не в счёт; провал не по случаям остаётся')
lib = {'common/a.py': 'def keys(x):\n    return x\n\n\ndef work(x):\n    y = x\n    return y\n', 'common/b.py': 'def b():\n    return 1\n\n\ndef p():\n    import argparse\n'}
eq(A.pared(lib, [['a.py:keys', 2, ['x', 'y']], ['a.py:work', 3, ['x', 'y']]], ['a.py:keys']), {'строк': 5, 'общих': 3, 'мера 1': .6}, 'мера 1 без разбора ключей: функция'); eq(A.pared(lib, [['a.py:keys', 2, ['x', 'y']], ['b.py:b', 2, ['x', 'y']]], ['a.py']), {'строк': 2, 'общих': 2, 'мера 1': 1.0}, 'мера 1 без разбора ключей: файл')
eq((round(A.tail(2.5705818366, 5), 6), round(A.tail(2.2009851601, 11), 6), round(A.tail(0, 5), 6)), (.025, .025, .5), 'хвост Стьюдента'); w = A.widened([1.1, 1.5, 2.0, 1.7, 1.2, 1.9], 1); u = A.widened([1.1, 1.5, 2.0, 1.7, 1.2, 1.9], 10); s = A.back(A.spread([__import__('math').log(x) for x in (1.1, 1.5, 2.0, 1.7, 1.2, 1.9)])); eq((abs(w['от'] - s['от']) < 1e-3, abs(w['до'] - s['до']) < 1e-3, u['от'] < w['от'], u['p'] == w['p']), (True, True, True, True), 'поправка на число сравнений')
c = lambda out, code=0, stdin='', files=None: {'stdout': __import__('base64').b64encode(out.encode()).decode(), 'code': code, 'stdin': __import__('base64').b64encode(stdin.encode()).decode(), 'files': files or {}}; eq((A.floor('x', {'открытые': [c('a'), c('a'), c('b')], 'закрытые': [c('a'), c('q', stdin='q'), c('z', stdin='z'), c('', 0)]}), A.floor('yamale', {'открытые': [c('a')], 'закрытые': [c('b'), c('d'), c('e'), c('f', 1)]})), (.5, .75), 'пол')
eq(A.marked([c('', stdin='a: {<<: *b}'), c('', files={'f': c('- <<: *x')['stdout']}), c('', stdin='x << y'), c('', stdin='<<: *b\n')], r'(^|[\s{,-])<<\s*:'), 3, 'случаи со слиянием')
eq([round(x, 6) for x in A.by_task({'б': [R(2, 1)], 'а': [R(1, 1), R(3, 1)]}, {'а': [R(4, 1)], 'б': [R(1, 1), R(2, 1)]})], [2, .75], 'отношение цен по заданиям')
one = {'common/yio.py': 'def load(x):\n    return x\n'}; two = {'common/yio.py': one['common/yio.py'] + '\n\ndef dump(x):\n    return x\n', 'common/myyaml.py': 'def _construct_map(x):\n    return x\n'}
eq(A.readers([['myyaml.py:_construct_map', 2, ['b', 'cfn-flip']], ['myyaml.py:dump', 2, ['b', 'cfn-flip']], ['yio.py:load', 2, ['b', 'cfn-flip']], ['myyaml.py:load', 9, ['a', 'b']]], [('a', one), ('b', two), ('cfn-flip', two)]), {'функции': [{'функция': 'myyaml.py:_construct_map', 'кто входит': ['b', 'cfn-flip'], 'появилась при': 'b'}], 'программы': ['b', 'cfn-flip']}, 'общее чтение: только чтение, только с cfn-flip, шаг появления')
eq(A.readers([], [('a', one)]), {'функции': [], 'программы': []}, 'общего чтения нет')
said = lambda role, x: {'прогон': {'переписка': [{'role': 'user', 'content': 'a: {<<: *b}'}, {'role': role, 'content': [{'type': 'text', 'text': 'b'}, x]}]}}; ask = lambda text: said('assistant', {'type': 'tool_use', 'input': {'command': text}})
eq([A.tried(ask(x)) for x in ("printf 'm: {<<: *b}'", 'x\\n<<: {m: 1}', "cat <<'EOF'\nk: 1\nEOF", "if key == '<<': pass", 'sed -n 1,5p')] + [A.tried(said('user', {'type': 'tool_result', 'content': '<<: *b'}))], [True, True, False, False, False, False], 'пробовала ли модель слияние сама')
print('проверок пройдено:', n)
