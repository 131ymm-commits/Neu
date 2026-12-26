"""Проверка эталона второй ветви на заглушках: свои крошечные «программы» с теми же точками подмены. Чужой код здесь не исполняется. Запуск: python3 -B test_one.py"""
import base64, os, sys, tempfile, types

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, HERE + '/one']
import yaml     # noqa: E402
import _one, one_count as C     # noqa: E402

n = 0


def eq(a, b, what):
    global n; n += 1
    if a != b: sys.exit(f'НЕ СОШЛОСЬ: {what}\n  вышло {a!r}\n  ждали {b!r}')


def module(name, **kw):
    m = types.ModuleType(name); m.__dict__.update(kw); sys.modules[name] = m
    if '.' in name: setattr(sys.modules[name.rsplit('.', 1)[0]], name.rsplit('.', 1)[1], m)
    return m


def fake_shyaml():
    class MyOrderedDict(dict): pass
    class EncapsulatedNode: pass
    class ShyamlSafeDumper(yaml.CSafeDumper): pass
    ShyamlSafeDumper.add_representer(MyOrderedDict, lambda d, x: d.represent_dict(x.items()))
    def rep(s, o): v = s.represent_data(o.__class__.__bases__[0](o)); v.tag = o.__class__.__name__; return v
    S = module('shyaml', MyOrderedDict=MyOrderedDict, EncapsulatedNode=EncapsulatedNode, ShyamlSafeDumper=ShyamlSafeDumper, represent_encapsulated_node=rep)
    def yaml_dump(v): return yaml.dump(v, default_flow_style=False, Dumper=S.ShyamlSafeDumper)
    ShyamlSafeDumper.add_multi_representer(EncapsulatedNode, rep); S.yaml_dump = yaml_dump; return S


def tagged(S, base, tag, value): return type(tag, (base, S.EncapsulatedNode), {})(value)


for on, letters, smile, breaks, word, mark in (((), '"\\xE9"\n', '"\\U0001F600"\n', "'x\n\n  y'\n", 'x\n', '!t bar\n'), (('letters',), 'é\n', '"\\U0001F600"\n', "'x\n\n  y'\n", 'x\n', '!t bar\n'), (('breaks',), '"\\xE9"\n', '"\\U0001F600"\n', '"x\\ny"\n', 'x\n', '!t bar\n'),
                                               (('letters', 'breaks', 'python'), 'é\n...\n', '😀\n...\n', '"x\\ny"\n', 'x\n...\n', "!t 'bar'\n")):
    S = fake_shyaml(); _one.shyaml(set(on)); D = S.MyOrderedDict
    eq(S.yaml_dump('é'), letters, f'shyaml {on}: буква'); eq(S.yaml_dump('😀'), smile, f'shyaml {on}: знак'); eq(S.yaml_dump('x\ny'), breaks, f'shyaml {on}: перенос'); eq(S.yaml_dump('x'), word, f'shyaml {on}: слово')
    eq(S.yaml_dump(tagged(S, str, '!t', 'bar')), mark, f'shyaml {on}: метка'); eq(S.yaml_dump(D([('b', 1), ('a', [1, D(c=2)])])), 'b: 1\na:\n- 1\n- c: 2\n', f'shyaml {on}: порядок и список')


def fake_cfn():
    class Loader(yaml.SafeLoader): pass
    def old(self, node, deep=False): return {self.construct_object(k, deep=deep): self.construct_object(v, deep=deep) for k, v in node.value}
    Loader.add_constructor('tag:yaml.org,2002:map', old); Loader.add_multi_constructor('!', lambda l, s, node: {'Fn::' + s: l.construct_scalar(node)})
    class Dumper(yaml.Dumper):
        def increase_indent(self, flow=False, indentless=False): return super().increase_indent(flow, False)
    T = module('cfn_tools', CfnYamlLoader=Loader); T.load_yaml = lambda s: yaml.load(s, Loader=T.CfnYamlLoader)
    module('cfn_tools.yaml_loader', CfnYamlLoader=Loader, construct_mapping=old, TAG_MAP='tag:yaml.org,2002:map'); module('cfn_tools.yaml_dumper', CfnYamlDumper=Dumper); return T, Dumper


def refuses(f, *a):
    try: f(*a)
    except Exception: return True
    return False


MERGE = 'b: &b {x: 1, y: 2}\nc:\n  <<: *b\n  y: 3\n'
T, W = fake_cfn(); eq(refuses(T.load_yaml, MERGE), True, 'заглушка cfn-flip без правил отказывается от <<, как и программа'); eq(refuses(T.load_yaml, '{\n\t"a": 1\n}\n'), True, 'и не читает табуляцию')
T, W = fake_cfn(); _one.cfn_flip({'merge'}); eq(T.load_yaml(MERGE)['c'], {'x': 1, 'y': 3}, 'cfn-flip: << раскрыто, свой ключ сильнее'); eq(T.load_yaml('a: !Ref x\n'), {'a': {'Fn::Ref': 'x'}}, 'своя метка осталась'); eq(refuses(T.load_yaml, '{\n\t"a": 1\n}\n'), True, 'табуляция - другое правило')
T, W = fake_cfn(); _one.cfn_flip({'tabs'}); eq(T.load_yaml('{\n\t"a": 1\n}\n'), {'a': 1}, 'cfn-flip: табуляция в JSON'); eq(T.load_yaml('a: !Ref x\n'), {'a': {'Fn::Ref': 'x'}}, 'своя метка у разборщика на C'); eq(refuses(T.load_yaml, MERGE), True, '<< - другое правило')
T, W = fake_cfn(); eq(yaml.dump({'a': [1]}, Dumper=W), 'a:\n  - 1\n', 'заглушка: список с отступом'); _one.cfn_flip({'merge', 'lists', 'tabs'}); eq(yaml.dump({'a': [1]}, Dumper=W), 'a:\n- 1\n', 'cfn-flip: список без отступа'); eq(T.load_yaml(MERGE)['c'], {'x': 1, 'y': 3}, 'всё вместе')


class TaggedValue:
    def __init__(self, tag, value): self.tag, self.value = tag, value
    def __eq__(self, o): return (self.tag, self.value) == (o.tag, o.value)
    __hash__ = None


def fake_remarshal():
    for m in ('remarshal', 'remarshal.codecs'): module(m)
    class Dec:
        def __init__(self, version=None): self.version = version
        def decode(self, data): return 'прежнее чтение'
    class Enc:
        def encode(self, data, options): return b'old'
    module('remarshal.document', TaggedValue=TaggedValue); return module('remarshal.codecs.yaml', YAMLDecoder=Dec, YAMLEncoder=Enc)


def opt(**kw): return types.SimpleNamespace(**{'expand_aliases': False, 'indent': 2, 'style': '', 'style_newline': None, 'version': None, 'width': 80, **kw})


M = fake_remarshal(); _one.remarshal(set()); eq((M.YAMLDecoder().decode(b'a: 1'), M.YAMLEncoder().encode({}, opt())), ('прежнее чтение', b'old'), 'remarshal без правил не тронут')
M = fake_remarshal(); _one.remarshal({'read', 'write'}); R = lambda s, v=None: M.YAMLDecoder(v).decode(s.encode()); P = lambda x, **kw: M.YAMLEncoder().encode(x, opt(**kw)).decode()
eq(R('a: yes\nb: 010\nc: 1:30\nd: 0o10\ne: 1e3\nf: 1.5\n'), {'a': True, 'b': 8, 'c': 90, 'd': '0o10', 'e': '1e3', 'f': 1.5}, 'remarshal: значения по YAML 1.1'); eq(R('a: 1\na: 2\n'), {'a': 2}, 'повтор ключа'); eq(R(MERGE)['c'], {'x': 1, 'y': 3}, '<<')
eq(R('a: !foo bar\nb: !foo [1]\nc: !foo {x: 1}\n'), {'a': TaggedValue('!foo', 'bar'), 'b': TaggedValue('!foo', [1]), 'c': TaggedValue('!foo', {'x': 1})}, 'метка со значением'); eq(R('a: yes', (1, 2)), 'прежнее чтение', 'названная версия 1.2'); eq(R('a: yes', (1, 1)), {'a': True}, 'названная версия 1.1')
for bad in ('a: [1', 'a: 1\n---\nb: 2\n', '? [1, 2]\n: x\n'):
    try: R(bad); eq(1, 0, 'отказ ' + bad)
    except ValueError as e: eq(str(e).startswith('Cannot parse as YAML ('), True, 'слова отказа ' + bad)
eq(P({'b': 'yes', 'a': [1, None], 'c': 'x\ny', 'd': 1e100, 'e': '1:30', 'f': 'é 😀'}), "b: 'yes'\na:\n- 1\n- null\nc: \"x\\ny\"\nd: 1.0e+100\ne: '1:30'\nf: é 😀\n", 'remarshal: запись'); eq(P('x'), 'x\n...\n', 'одиночное значение'); eq(P({'a': set('zyxwvu')}), 'a: !!set\n' + ''.join(f'  {c}: null\n' for c in 'uvwxyz'), 'множество по порядку')
eq(P({'a': 'x\ny', 'b': 'z'}, style_newline='|'), 'a: |-\n  x\n  y\nb: z\n', 'вид текста с переносами задан'); eq(P({'a': 'x\ny', 'b': 'z', 'c': 1}, style='"'), '"a": "x\\ny"\n"b": "z"\n"c": !!int "1"\n', 'вид задан для всех'); eq(P({'a': 1}, version=(1, 2)), '%YAML 1.2\n---\na: 1\n', 'версия названа')
x = [1]; eq(P({'a': x, 'b': x}), 'a: &id001\n- 1\nb: *id001\n', 'ссылка'); eq(P({'a': x, 'b': x}, expand_aliases=True), 'a:\n- 1\nb:\n- 1\n', 'ссылки раскрыты'); eq(P({'a': TaggedValue('!foo', 'bar'), 'b': TaggedValue('!foo', [1])}), "a: !foo 'bar'\nb: !foo\n- 1\n", 'метка наружу')
eq(P({'a': {'b': [{'c': 1}]}}, indent=4), 'a:\n    b:\n    -   c: 1\n', 'отступ 4'); eq(P({'a': 'word ' * 10}, width=20).count('\n') > 2, True, 'ширина')
try: P({'a': object()}); eq(1, 0, 'непечатное')
except ValueError as e: eq(str(e).startswith('Cannot convert data to YAML ('), True, 'слова отказа записи')

for m in ('yamale', 'yamale.readers'): module(m)
Y = module('yamale.readers.yaml_reader', _parsers={'pyyaml': lambda f: list(yaml.load_all(f, Loader=yaml.CSafeLoader)), 'ruamel': 'не тронут'})
_one.yamale(set()); eq(refuses(Y._parsers['pyyaml'], 'a: !foo 1\n'), True, 'yamale без правил отказывается'); _one.yamale({'tags'}); eq((Y._parsers['pyyaml']('a: !foo 1\n---\nb: !foo [2]\n'), Y._parsers['ruamel']), ([{'a': '1'}, {'b': [2]}], 'не тронут'), 'yamale: значение под меткой')
os.environ['ONE_RULES'] = 'letters,чужое'; eq(_one.rules('shyaml'), {'letters'}, 'правила из окружения'); os.environ['ONE_RULES'] = ''; eq(_one.rules('shyaml'), set(), 'пусто - ни одного'); del os.environ['ONE_RULES']; eq(_one.rules('remarshal'), {'read', 'write'}, 'без переменной - все')


class Box:
    """Подставной судья: ответ зависит от включённых правил. bad - какую поломку показать."""
    def __init__(self, bad=''): self.bad = bad
    def cases(self, image, ws, job, timeout=0):
        on = set(filter(None, job['env']['ONE_RULES'].split(','))); out = []
        for c in job['cases']:
            t = 'x'; k = int(c['id'])
            if k == 1 and 'letters' in on: t = 'l'
            if k == 2 and {'breaks', 'python'} <= on: t = 'bp'
            if k == 3 and 'python' in on: t = 'p'
            if self.bad == 'без правил' and k == 0 and not on: t = 'сломано'
            if self.bad == 'не повторяется' and k == 0 and job['env']['PYTHONHASHSEED'] == '1': t = 'иначе'
            if self.bad == 'без объяснения' and k == 0 and len(on) == 3: t = 'все трое'
            if self.bad == 'без объяснения' and k == 0 and len(on) == 2: t = 'двое'
            out.append({'id': c['id'], 'out': base64.b64encode(t.encode()).decode(), 'code': 0, 'err': '', 'timeout': self.bad == 'завис' and k == 0 and 'python' in on})
        return out


import json, lzma     # noqa: E402
with tempfile.TemporaryDirectory() as t:
    c = lambda i: {'id': f'{i:03d}', 'kind': 'к', 'args': [], 'stdin': None, 'files': {}, 'stdout': base64.b64encode(b'x').decode(), 'code': 0}
    with lzma.open(t + '/shyaml.json.xz', 'wt') as f: json.dump({'открытые': [c(0), c(1)], 'закрытые': [c(2)], 'запас': [c(3)]}, f)
    r = C.main(t, t + '/o.xz', Box(), ('shyaml',))['shyaml']; w = r['счёт']
    eq(w['изменилось'], {'нет правил': [0, 0], 'только letters': [1, 1], 'только breaks': [0, 0], 'только python': [0, 1], 'без letters': [1, 2], 'без breaks': [1, 2], 'без python': [1, 1], 'все': [2, 3], 'все, второй раз': [2, 3]}, 'счёт по правилам')
    eq({x['id']: x['правила'] for x in r['ответы']}, {'001': ['letters'], '002': ['вместе: breaks, python'], '003': ['python']}, 'чьё это изменение'); eq((w['без объяснения'], w['эталон не повторился'], w['зависли']), ([], 0, []), 'замечаний нет')
    eq(C.main(t, t + '/o.xz', Box('без правил'), ('shyaml',))['shyaml']['счёт']['изменилось']['нет правил'], [1, 1], 'поломка без правил видна'); eq(C.main(t, t + '/o.xz', Box('не повторяется'), ('shyaml',))['shyaml']['счёт']['эталон не повторился'], 1, 'неповторимость видна')
    eq(C.main(t, t + '/o.xz', Box('без объяснения'), ('shyaml',))['shyaml']['счёт']['без объяснения'], ['000'], 'необъяснённая перемена видна')
    eq(C.main(t, t + '/o.xz', Box('завис'), ('shyaml',))['shyaml']['счёт']['зависли'], ['000'], 'зависание видно')
print(f'эталон: {n} проверок прошли')
