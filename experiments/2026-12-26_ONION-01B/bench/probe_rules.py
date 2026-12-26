"""ONION-01B: где четыре исходные программы YAML не согласны. Работает внутри контейнера onion01:orig, модель не вызывается. Это подготовка списка отличий, а не замер.
1. Чтение: один и тот же текст - четырём читателям (функции самих программ), печатается, что получилось.
2. Запись: одни и те же данные - трём писателям YAML и двум писателям JSON, через команды.
3. Команды целиком: что видит человек, код выхода.
Запуск: python3 -I probe_rules.py ВЫХОД.json"""
import datetime, io, json, math, os, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

READ = {
 'слияние': 'base: &b {x: 1, y: 2}\nc:\n  <<: *b\n  y: 3\n', 'слияние списком': 'a: &a {x: 1}\nb: &b {x: 2, z: 3}\nc:\n  <<: [*a, *b]\n', 'слияние без анкера': 'c:\n  <<: {x: 1}\n  y: 2\n', 'слияние после ключа': 'b: &b {x: 1, y: 2}\nc:\n  y: 3\n  <<: *b\n  z: 4\n',
 'да и нет': 'a: yes\nb: No\nc: on\nd: OFF\ne: y\nf: n\ng: true\nh: False\n', 'восьмеричное 1.1': 'a: 010\nb: 0777\nc: 08\n', 'восьмеричное 1.2': 'a: 0o10\nb: 0o777\n', 'шестнадцатеричное и двоичное': 'a: 0x1F\nb: 0b101\n', 'подчёркивание в числе': 'a: 1_000\nb: 1_000.5\n', 'шестидесятеричное': 'a: 1:30\nb: 12:30:45\nc: 1:30.5\n',
 'дробные': 'a: 1.5\nb: 1e3\nc: 1.5e3\nd: 1.5e+3\ne: .5\nf: 1.\ng: .inf\nh: -.inf\ni: .nan\n', 'целые': 'a: 0\nb: -7\nc: +7\nd: 12345678901234567890\n', 'пустое значение': 'a:\nb: ~\nc: null\nd: Null\ne: NULL\nf: ""\n',
 'дата': 'a: 2020-01-02\n', 'дата и время': 'a: 2020-01-02T03:04:05Z\nb: 2020-01-02 03:04:05.5 +02:00\nc: 2020-01-02 03:04:05\n', 'повтор ключа': 'a: 1\nb: 2\na: 3\n', 'повтор ключа внутри': 'x:\n  a: 1\n  a: 2\n',
 'своя метка у слова': 'a: !foo bar\n', 'своя метка у списка': 'a: !foo [1, 2]\n', 'своя метка у словаря': 'a: !foo {x: 1}\n', 'метка Ref': 'a: !Ref bar\nb: !GetAtt x.y\nc: !Sub "z"\n', 'полная метка': 'a: !<tag:example.com,2020:t> 1\n', 'метка через ручку': '%TAG !e! tag:example.com,2020:\n---\na: !e!t 1\n',
 'метки языка': 'a: !!str 12\nb: !!int "3"\nc: !!float 1\nd: !!bool "yes"\n', 'двоичные': 'a: !!binary aGVsbG8=\n', 'множество': 'a: !!set {x, y}\n', 'упорядоченный словарь': 'a: !!omap [x: 1, y: 2]\n', 'пары': 'a: !!pairs [x: 1, x: 2]\n', 'метка Python': 'a: !!python/tuple [1, 2]\n',
 'два документа': 'a: 1\n---\nb: 2\n', 'документ с концом': '---\na: 1\n...\n', 'пустой вход': '', 'только примечание': '# x\n', 'пустой документ': '---\n', 'null целиком': 'null\n', 'слово целиком': 'hello\n', 'список целиком': '- 1\n- 2\n',
 'ключ число': '1: a\n1.5: b\n', 'ключ да': 'yes: a\ntrue: b\n', 'ключ пустой': '~: a\n', 'ключ дата': '2020-01-01: a\n', 'ключ список': '? [1, 2]\n: x\n', 'ключ словарь': '? {a: 1}\n: x\n', 'порядок ключей': 'b: 1\na: 2\nc: 3\n',
 'ссылка': 'a: &x [1, 2]\nb: *x\n', 'ссылка на себя': 'a: &x [1, *x]\n', 'неизвестная ссылка': 'a: *x\n', 'знак равенства': 'a: =\n', 'метка порядка байтов': '\ufeffa: 1\n', 'не ASCII': 'a: "é ü 😀"\nб: в\n', 'табуляция': 'a:\n\t- 1\n', 'обрыв': 'a: [1, 2\n', 'знак процента': 'a: %x\n', 'двоеточие внутри': 'a: b: c\n', 'управляющий знак': 'a: "\\x01"\nb: x\x01y\n',
 'указание 1.1': '%YAML 1.1\n---\na: yes\nb: 010\n', 'указание 1.2': '%YAML 1.2\n---\na: yes\nb: 010\n', 'блок строк': 'a: |\n  x\n  y\nb: >\n  x\n  y\nc: |-\n  z\n', 'JSON как YAML': '{"a": [1, 2.0, true, null], "b": {"c": "d"}}\n', 'JSON с табуляцией': '{\n\t"a": 1\n}\n', 'JSON с повтором': '{"a": 1, "a": 2}\n', 'JSON с датой': '{"a": "2020-01-01"}\n', 'JSON с NaN': '{"a": NaN}\n',
}
WRITE = {
 'слова': {'a': 'x', 'b': '', 'c': 'yes', 'd': 'null', 'e': '12', 'f': '1.5', 'g': 'a: b', 'h': '# x', 'i': '- x', 'j': "it's", 'k': 'say "x"', 'l': ' x ', 'm': '0123', 'n': 'true', 'o': '2020-01-01', 'p': '*x', 'q': '1:30', 'r': '010', 's': '0o10', 't': 'on', 'u': '~', 'v': '=', 'w': '<<'},
 'не ASCII': {'a': 'é ü', 'b': '😀', 'имя': 'в'}, 'строки': {'a': 'x\ny', 'b': 'x\ny\n', 'c': 'x\n\n', 'd': '\nx', 'e': ' x\ny', 'f': 'a\tb', 'g': 'a\r\nb'},
 'длинная строка': {'a': 'word ' * 30 + 'end', 'b': 'x' * 100, 'c': 'word ' * 60 + 'end'}, 'числа': {'a': 1, 'b': -2.5, 'c': 1e100, 'd': 1.0, 'e': True, 'f': False, 'g': None, 'h': 10 ** 25, 'i': 1e-7},
 'вложенность': {'a': [1, [2, 3], {'x': 1, 'y': [4]}], 'b': {'c': {'d': []}, 'e': {}}, 'f': [{'g': 1}, {'h': 2}]}, 'список': [1, 'a', None], 'слово': 'x', 'число': 5, 'ничего': None, 'порядок': {'b': 1, 'a': 2, '10': 3, '9': 4}, 'повторный кусок': {'a': [1, 2], 'b': [1, 2]},
}
FROM_YAML = {'дата наружу': 'a: 2020-01-02\nb: 2020-01-02T03:04:05Z\n', 'двоичные наружу': 'a: !!binary aGVsbG8=\n', 'ключи наружу': '1: a\ntrue: b\n~: c\n', 'бесконечность наружу': 'a: .inf\nb: .nan\n', 'ссылка наружу': 'a: &x [1, 2]\nb: *x\n', 'множество наружу': 'a: !!set {x, y}\n', 'метка наружу': 'a: !foo bar\n'}


def plain(x, seen=()):
    """Данные словами, одинаково для всех программ: свои обёртки программ снимаются, метка остаётся."""
    if id(x) in seen: return '<сам в себе>'
    q = (*seen, id(x)); t = type(x)
    tag = getattr(x, 'tag', None) if t.__name__ == 'TaggedValue' else t.__name__ if any(b.__name__ == 'EncapsulatedNode' for b in t.__mro__) else None
    if tag is not None: return f'<{tag}>' + plain(x.value if t.__name__ == 'TaggedValue' else t.__bases__[0](x), q)
    if isinstance(x, dict): return '{' + ', '.join(f'{plain(k, q)}: {plain(v, q)}' for k, v in dict.items(x)) + '}'
    if isinstance(x, (list, tuple)): return ('[%s]' if isinstance(x, list) else '(%s)') % ', '.join(plain(v, q) for v in x)
    if isinstance(x, (set, frozenset)): return 'set{' + ', '.join(sorted(plain(v, q) for v in x)) + '}'
    if isinstance(x, datetime.datetime): return 'datetime ' + x.isoformat()
    if isinstance(x, datetime.date): return 'date ' + x.isoformat()
    if isinstance(x, bool) or x is None: return str(x)
    if isinstance(x, float): return 'float ' + repr(float(x))
    if isinstance(x, int): return 'int ' + repr(int(x))
    if isinstance(x, bytes): return repr(bytes(x))
    return json.dumps(str(x), ensure_ascii=False) if isinstance(x, str) else f'{t.__name__} {x!r}'


def readers():
    import cfn_tools, shyaml, yaml
    from remarshal import codec
    import remarshal.main                                      # noqa: F401  регистрирует форматы
    from yamale.readers import parse_yaml
    return {'shyaml': lambda s: list(yaml.load_all(io.StringIO(s), Loader=shyaml.ShyamlSafeLoader)), 'cfn-flip': lambda s: [cfn_tools.load_yaml(s)], 'remarshal': lambda s: [codec.decode('yaml', s.encode('utf-8', 'surrogatepass'))],
            'yamale': lambda s: parse_yaml(content=s), 'yamale -p ruamel': lambda s: parse_yaml(content=s, parser='ruamel')}


def tell(f, s):
    try: v = f(s)
    except RecursionError: return 'ОТКАЗ: слишком глубоко'
    except BaseException as e: return f'ОТКАЗ: {type(e).__name__}: ' + ' '.join(str(e).split())[:140]
    return ' --- '.join(map(plain, v)) if v else '(нет документов)'


def call(cmd, data, files=None):
    with tempfile.TemporaryDirectory() as t:
        for f, x in (files or {}).items(): open(os.path.join(t, f), 'wb').write(x)
        r = subprocess.run(cmd, input=data, capture_output=True, cwd=t, timeout=60, env={**os.environ, 'LC_ALL': 'C.UTF-8', 'PYTHONHASHSEED': '0'})
        return {'код': r.returncode, 'вывод': r.stdout.decode('utf-8', 'backslashreplace'), 'ошибка': ' '.join(r.stderr.decode('utf-8', 'replace').split())[-160:]}


def main(out):
    R = readers(); res = {'чтение': {k: {'вход': s, **{p: tell(f, s) for p, f in R.items()}} for k, s in READ.items()}, 'запись YAML': {}, 'запись JSON': {}, 'команды': {}}; jobs = []
    enc = lambda x: json.dumps(x, ensure_ascii=False).encode()
    for k, x in WRITE.items():
        jobs += [('запись YAML', k, 'shyaml', ['shyaml', '-y', 'get-value'], enc(x)), ('запись YAML', k, 'cfn-flip', ['cfn-flip', '-y'], enc(x)), ('запись YAML', k, 'remarshal', ['remarshal', '-f', 'json', '-t', 'yaml'], enc(x)),
                 ('запись JSON', k, 'cfn-flip', ['cfn-flip', '-i', 'json', '-o', 'json'], enc(x)), ('запись JSON', k, 'remarshal', ['remarshal', '-f', 'json', '-t', 'json'], enc(x)), ('запись JSON', k, 'remarshal --indent 4', ['remarshal', '-f', 'json', '-t', 'json', '--indent', '4'], enc(x))]
    for k, s in FROM_YAML.items():
        b = s.encode(); jobs += [('запись YAML', k, 'shyaml', ['shyaml', '-y', 'get-value'], b), ('запись YAML', k, 'cfn-flip', ['cfn-flip', '-i', 'yaml', '-o', 'yaml'], b), ('запись YAML', k, 'remarshal', ['remarshal', '-f', 'yaml', '-t', 'yaml'], b), ('запись JSON', k, 'cfn-flip', ['cfn-flip', '-i', 'yaml', '-o', 'json'], b), ('запись JSON', k, 'remarshal', ['remarshal', '-f', 'yaml', '-t', 'json'], b), ('запись JSON', k, 'remarshal -k', ['remarshal', '-f', 'yaml', '-t', 'json', '-k'], b)]
    for k in ('слияние', 'повтор ключа', 'своя метка у слова', 'два документа', 'пустой вход', 'только примечание', 'да и нет', 'дата', 'ключ список', 'метка порядка байтов', 'обрыв', 'ссылка на себя', 'JSON с табуляцией', 'JSON с повтором'):
        b = READ[k].encode(); jobs += [('команды', k, 'shyaml get-value', ['shyaml', 'get-value'], b), ('команды', k, 'cfn-flip', ['cfn-flip'], b), ('команды', k, 'cfn-flip -n', ['cfn-flip', '-n'], b), ('команды', k, 'remarshal yaml-yaml', ['remarshal', '-f', 'yaml', '-t', 'yaml'], b), ('команды', k, 'yamale any', ['yamale', 'd.yaml'], (b, b'any()\n'))]
    def go(j):
        part, k, who, cmd, data = j; return part, k, who, call(cmd, b'', {'d.yaml': data[0], 'schema.yaml': data[1]}) if isinstance(data, tuple) else call(cmd, data)
    with ThreadPoolExecutor(4) as ex:
        for part, k, who, r in ex.map(go, jobs): res[part].setdefault(k, {})[who] = r
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); print('чтение', len(res['чтение']), 'записей; вызовов команд', len(jobs), '; из них с кодом не 0:', sum(r['код'] != 0 for p in ('запись YAML', 'запись JSON', 'команды') for d in res[p].values() for r in d.values()))
    print('читатели согласны все четверо:', sum(len({v[p] for p in ('shyaml', 'cfn-flip', 'remarshal', 'yamale')}) == 1 for v in res['чтение'].values()), 'из', len(res['чтение']))


if __name__ == '__main__': main(sys.argv[1])
