"""Проверка второго шага на заглушках: просьбы, порядок, наборы двух ветвей, меры. Чужой код здесь не исполняется, сети и ключа нет. Запуск: python3 -B test_branches.py"""
import argparse, base64, json, lzma, math, os, re, sys, tempfile

import yaml

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import branch_measure as M, branch_sets as S, branches as R, probe_rules as PR, shared_docs as D      # noqa: E402
import judge as J, pilot as X, purse as P      # noqa: E402

n = 0


def eq(a, b, what):
    global n; n += 1
    if a != b: sys.exit(f'НЕ СОШЛОСЬ: {what}\n  вышло {a!r}\n  ждали {b!r}')


class Words(yaml.SafeDumper): pass      # писатель YAML, собранный только по словам просьбы «правило»
Words.add_representer(str, lambda d, t: d.represent_scalar('tag:yaml.org,2002:str', t, style='"' if '\n' in t else None)); by_words = lambda k: yaml.dump(PR.WRITE[k], Dumper=Words, default_flow_style=False, allow_unicode=True, sort_keys=False)


# просьбы: у ветвей разные только правила; мера и ожидания в просьбе не названы
for done in ([], ['shyaml', 'remarshal']):
    a, b = (R.task(k, 'yamale', done) for k in ('точно', 'правило')); eq(a.replace(R.RULES['точно'], '#'), b.replace(R.RULES['правило'], '#'), 'просьбы равны вне правил'); eq(re.findall(r'\b(?:share|percent|measured?|score|points|two or more commands|branch|experiment)\b|[{}]', a + b), [], 'лишнее в просьбе'); eq(re.search(r'move the program `([^`]+)` into the body', a)[1], 'yamale', 'заглушка узнаёт программу')
# просьбы: каждая фраза о поведении программ сверена с таблицей их поведения (rules.json: W - исходные, V - эталон), с исходниками или с наборами; выпала фраза или поправлена - проверка упадёт
G = os.path.join(HERE, '../../../gha_out'); W, V = (json.load(open(f'{G}/{d}/rules.json')) for d in ('onion01b_rules', 'onion01b_sets')); src = lambda f: open(f'{G}/onion01_fetch/src/{f}').read(); three = S.FOUR[:3]; OLD = {'shyaml', 'cfn-flip', 'yamale'}
who = lambda f, v=S.FOUR: {p for p in v if f(p)}; read = lambda k, p, t=W: t['чтение'][k][p]; put = lambda k, p, t=W: t['запись YAML'][k][p]['вывод']; refuse = lambda k, t=W: who(lambda p: read(k, p, t).startswith('ОТКАЗ')); says = lambda k, x, t=W: who(lambda p: x in read(k, p, t)); every = set(S.FOUR)
pair = lambda p: [(a, b) for x, y in [[J.load_set(f'{G}/onion01b_sets/{e}/sets/{p}.json.xz') for e in ('exact', 'rule')]] for part in ('открытые', 'закрытые') for a, b in zip(x[part], y[part])]; same = lambda a, b: (a['stdout'], a['code']) == (b['stdout'], b['code']); out = lambda c: base64.b64decode(c['stdout']).decode(); opt = lambda c, k: c['args'][c['args'].index(k) + 1] if k in c['args'] else None
SHY, CFN, REM = src('shyaml/shyaml.py'), src('cfn-flip/cfn_tools/yaml_dumper.py'), src('remarshal/src/remarshal/codecs/yaml.py'); STYLES = 'the special styles of cfn-flip for long texts, for account numbers and, with -c, for texts with line breaks'
styles = 'style=">"' in src('cfn-flip/cfn_flip/yaml_dumper.py') and 'AWS_ACCOUNT_ID, value' in CFN and 'style = "|"' in src('cfn-flip/cfn_clean/yaml_dumper.py') and all('-c' in a['args'] and ': |-\n' in out(a) and same(a, b) for a, b in pair('cfn-flip') if a['id'] == '051')
SAID = {'точно': {
 'shyaml, cfn-flip and yamale read YAML with PyYAML (YAML 1.1)': all(re.search(r'^\s*import yaml$', src(f), re.M) for f in ('shyaml/shyaml.py', 'cfn-flip/cfn_tools/yaml_loader.py', 'yamale/yamale/readers/yaml_reader.py')) and '"pyyaml": _pyyaml' in src('yamale/yamale/readers/yaml_reader.py'),
 'yes, no, on and off are booleans': says('да и нет', '"a": True, "b": False, "c": True, "d": False') == OLD, '010 is 8': says('восьмеричное 1.1', '"a": int 8,') == OLD, '1:30 is 90': says('шестидесятеричное', '"a": int 90,') == OLD, 'of two equal keys the last one wins': says('повтор ключа', '"a": int 3') == OLD,
 'remarshal reads it with ruamel.yaml (YAML 1.2)': 'import ruamel.yaml' in REM, 'yes, no, on, off and 1:30 are text': '"a": "yes", "b": "No", "c": "on", "d": "OFF"' in read('да и нет', 'remarshal') and '"a": "1:30"' in read('шестидесятеричное', 'remarshal'), '010 is 10': '"a": int 10' in read('восьмеричное 1.1', 'remarshal'), 'a repeated key is an error': refuse('повтор ключа') == refuse('повтор ключа внутри') == {'remarshal'},
 '`<<` is expanded, but cfn-flip refuses it': refuse('слияние') == refuse('слияние списком') == {'cfn-flip'}, 'keeps the tag in shyaml and remarshal': says('своя метка у слова', '<!foo>') == {'shyaml', 'remarshal'}, 'is an error in yamale': refuse('своя метка у слова') == refuse('своя метка у словаря') == {'yamale'}, 'cfn-flip turns short function tags such as !Ref into their long form': read('метка Ref', 'cfn-flip') == '{"a": {"Ref": "bar"}, "b": {"Fn::GetAtt": ["x", "y"]}, "c": {"Fn::Sub": "z"}}',
 "shyaml writes YAML with PyYAML's CSafeDumper (the one written in C) and default_flow_style=False": 'CSafeDumper as SafeDumper' in SHY and bool(re.search(r'yaml\.dump\(value, default_flow_style=False,\s*Dumper=ShyamlSafeDumper\)', SHY)) and 'allow_unicode' not in SHY, "cfn-flip with PyYAML's Dumper (the one written in Python), default_flow_style=False and allow_unicode=True": 'class CfnYamlDumper(yaml.Dumper, CfnEmitter)' in CFN and bool(re.search(r'default_flow_style=False,\s*allow_unicode=True', src('cfn-flip/cfn_flip/__init__.py'))), 'remarshal with ruamel.yaml, YAML(pure=True) and default_flow_style = False': bool(re.search(r'ruamel\.yaml\.YAML\(pure=True\)\s*yaml\.default_flow_style = False', REM)),
 'Lists are indented under their key only in cfn-flip': who(lambda p: put('вложенность', p).startswith('a:\n  - 1'), three) == {'cfn-flip'}, 'letters outside ASCII are escaped only in shyaml': who(lambda p: '\\x' in put('не ASCII', p), three) == {'shyaml'}, 'a tagged word is quoted only in cfn-flip': who(lambda p: "!foo 'bar'" in put('метка наружу', p), three) == {'cfn-flip'}, 'words such as yes are left without quotes only in remarshal': who(lambda p: 'c: yes\n' in put('слова', p), three) == {'remarshal'},
 'A single value is followed by a line `...` only in cfn-flip': all(who(lambda p: put(k, p).endswith('\n...\n'), three) == {'cfn-flip'} for k in ('слово', 'число', 'ничего')), 'starts on a new line only in remarshal': all(who(lambda p: put(k, p).startswith('\n'), three) == {'remarshal'} for k in ('слово', 'число', 'ничего')), 'is written in double quotes by cfn-flip and remarshal and in single quotes by shyaml': who(lambda p: put('строки', p).startswith('a: "x\\ny"\n'), three) == {'cfn-flip', 'remarshal'} and put('строки', 'shyaml').startswith("a: 'x\n\n  y'\n"), STYLES: styles},
 'правило': {
 "YAML is read the way PyYAML's SafeLoader reads it (YAML 1.1)": all(len({read(k, p, V) for p in S.FOUR}) == 1 and read(k, 'yamale', V) == read(k, 'yamale') for k in ('да и нет', 'восьмеричное 1.1', 'восьмеричное 1.2', 'шестидесятеричное', 'дробные', 'целые', 'пустое значение', 'дата', 'дата и время', 'повтор ключа', 'повтор ключа внутри', 'слияние', 'слияние списком', 'метки языка', 'ключ да', 'блок строк', 'указание 1.2')),
 'yes, no, on and off are booleans': says('да и нет', '"a": True, "b": False, "c": True, "d": False', V) == every, '010 is 8': says('восьмеричное 1.1', '"a": int 8,', V) == every, '1:30 is 90': says('шестидесятеричное', '"a": int 90,', V) == every, '`<<` is expanded': refuse('слияние', V) == refuse('слияние списком', V) == set(), 'of two equal keys the last one wins': says('повтор ключа', '"a": int 3', V) == every,
 'A value with an unknown tag is read as the plain value; a program that can print tags keeps the tag': read('своя метка у слова', 'yamale', V) == '{"a": "bar"}' and says('своя метка у слова', '<!foo>"bar"', V) == {'shyaml', 'remarshal'}, 'cfn-flip still turns short function tags such as !Ref into their long form': read('метка Ref', 'cfn-flip', V) == read('метка Ref', 'cfn-flip') and 'Fn::GetAtt' in read('метка Ref', 'cfn-flip'),
 "YAML is written the way PyYAML's SafeDumper (the one written in Python, not the C one) writes it with default_flow_style=False, allow_unicode=True and sort_keys=False": all(put(k, p, V) == by_words(k) for k in ('не ASCII', 'строки', 'вложенность', 'список', 'слово', 'число', 'ничего', 'порядок', 'повторный кусок') for p in three) and all(put(k, 'remarshal', V) == by_words(k) for k in ('слова', 'длинная строка', 'числа')),
 'lists are not indented under their key': who(lambda p: put('вложенность', p, V).startswith('a:\n- 1'), three) == set(three), 'a tagged word is quoted': who(lambda p: "!foo 'bar'" in put('метка наружу', p, V), three) == set(three), 'a single value is followed by a line `...`': all(who(lambda p: put(k, p, V).endswith('\n...\n'), three) == set(three) for k in ('слово', 'число', 'ничего')), 'A text with a line break is written in double quotes': who(lambda p: put('строки', p, V).startswith('a: "x\\ny"\n'), three) == set(three), STYLES: styles,
 'With the format yaml-1.2 remarshal still reads YAML by the rules of YAML 1.2, as ruamel.yaml does, but writes it like all other YAML': [same(a, b) for a, b in pair('remarshal') if opt(a, '-f') == 'yaml-1.2'] == [True] and sorted(a['id'] for a, b in pair('remarshal') if opt(a, '-t') == 'yaml-1.2' and not same(a, b)) == ['207', '214', '225'], 'The option -p ruamel of yamale stays as it is': {same(a, b) for a, b in pair('yamale') if 'ruamel' in a['args']} == {True}}}
for k, v in SAID.items():
    eq([x for x, ok in v.items() if not ok], [], f'фраза просьбы «{k}» неверна'); eq([x for x in v if R.RULES[k].count(x) != 1], [], f'фразы нет в просьбе «{k}»'); rest = R.RULES[k].split('- Reading')[1].replace('options, line width, the layout of JSON, what a program does with several documents or an empty input, and', '')
    for x in sorted(v, key=len, reverse=True): rest = rest.replace(x, '')
    eq([x for x in re.split(r'[.;:\n]', rest) if len(x.split()) > 9], [], f'фраза просьбы «{k}» без сверки')
eq(abs(len(R.RULES['точно'].split()) - len(R.RULES['правило'].split())) <= 40, True, 'просьбы одной подробности')
eq('still empty' in R.task('точно', 'shyaml', []), True, 'первая программа'); eq('`shyaml`, `remarshal`' in a, True, 'соседи названы')
# порядок: у пары один порядок программ, повторы 1-3 - как в пилоте, ветви чередуются по жребию
w = R.plan(5); eq([x[1] for x in w], [1, 1, 2, 2, 3, 3, 4, 4, 5, 5], 'повторы'); eq(all(w[i][2] == w[i + 1][2] and {w[i][0], w[i + 1][0]} == {'точно', 'правило'} for i in range(0, 10, 2)), True, 'пары'); eq([x[2] for x in w[:6:2]], X.orders('yaml', 3), 'порядок пилота'); eq(w[:6], R.plan(3), 'первые три пары не зависят от числа повторов')
# ветвь: свои папки, общий кошелёк, свой образ, своя просьба
with tempfile.TemporaryDirectory() as t:
    a = argparse.Namespace(sets=t + '/s', out=t + '/o', prior='p1,p2', limit=1.0, model='haiku', effort='medium', bodies=None, step_cost=0.0, sleep=None); purse = P.Purse(1.0); two = {b: R.Branch(a, None, b, purse) for b in R.BRANCH}
    eq([(b.a.sets, b.a.out, b.prior) for b in two.values()], [(f'{t}/s/{e}', f'{t}/o/{e}', [f'p1/{e}', f'p2/{e}']) for e in ('exact', 'rule')], 'папки ветвей'); eq(two['точно'].purse is two['правило'].purse is purse, True, 'кошелёк общий'); eq(a.out, t + '/o', 'исходные настройки целы'); got = []
    X.Bench.job, old = (lambda self, *k: got.append(k)), X.Bench.job; [b.job('id', 'build', 'старая просьба', 'ws', ['source'], 'orig', 'libs', {}, 'body', None, 'yamale', ['shyaml'], {}, {}) for b in two.values()]; X.Bench.job = old
    eq([(k[2] == R.task(b, 'yamale', ['shyaml']), k[5], k[6]) for b, k in zip(two, got)], [(True, 'orig', 'libs'), (True, 'one', 'libs')], 'просьба и образ')
    # заглушка one кладёт эталон и зовёт его; сценарий good остаётся копией исходной программы
    os.makedirs(t + '/s/exact/sets'); q = R.Stub('one', t + '/s/exact').plan(R.task('правило', 'cfn-flip', [])); flat = [x for step in q for x in step]; eq([x['path'].split('/')[-1] for tool, x in flat if x.get('command') == 'create'], ['_one.py', 'gate.py', 'lone.py', 'cfn_flip.py'], 'эталон в теле'); eq('launch("cfn-flip")' in next(x['file_text'] for _, x in flat if x.get('path', '').endswith('cfn_flip.py')), True, 'команда зовёт эталон')
    eq(any('_one' in json.dumps(x) for step in R.Stub('good', t + '/s/exact').plan(R.task('правило', 'cfn-flip', [])) for _, x in step), False, 'good без эталона')
    # все сценарии сухого прогона на всех программах: сам ход заглушки строится, сведения о пакете remarshal копируются везде, где копируется он сам
    for scene in ('good', 'one', 'spy'):
        for p in S.FOUR: q = R.Stub(scene, t + '/s/exact').plan(R.task('точно', p, [])); eq((len(q) > 2, sum('remarshal-*.dist-info' in json.dumps(x) for step in q for _, x in step)), (True, int(p == 'remarshal' and scene != 'spy')), f'заглушка {scene}, {p}')
# деньги: новая пара не начинается, если на неё может не хватить; ветви поровну; цена цепочки - по самой дорогой из виденных
class Paid:
    def __init__(self, purse, usd): self.purse, self.usd, self.rows, self.branch, self.log = purse, usd, [], None, []
    def guard(self, f, *a): f(*a)
    def build(self, b, r, order): self.branch = b; self.purse.spent += self.usd; self.rows += [{'повтор': r, 'цена': self.usd / 4}] * 4; self.log.append(r)


for limit, usd, want in ((3.2, 0.25, [1, 2, 3, 4, 5]), (3.2, 0.40, [1, 2, 3]), (3.2, 0.30, [1, 2, 3, 4]), (0.876, 0.01, [1]), (0.5, 0.01, [])):
    purse = P.Purse(limit); two = {b: Paid(purse, usd) for b in R.BRANCH}; left = R.waves(R.plan(5), two, purse, 4); eq([sorted(b.log) for b in two.values()], [want, want], f'пары при пределе {limit} и цене {usd}'); eq((len(left), purse.spent <= limit), (10 - 2 * len(want), True), 'не начато')
# общие входы: 10 видов по 5, открытый первый, тексты у программ одни и те же
text = lambda c: c['stdin'] or c['files'].get('in.yaml') or c['files'].get('data.yaml'); all4 = {p: D.cases(p) for p in S.FOUR}
for p, v in all4.items(): eq((len(v), sum(c['open'] for c in v), [text(c) for c in v] == [text(c) for c in all4['shyaml']], v == D.cases(p)), (50, 10, True, True), f'общие входы {p}')
eq(all(set(c['args']) & {'get-value', 'get-type', 'values', 'key-values', 'keys', 'get-values'} for c in all4['shyaml']), True, 'у shyaml есть действие')
for p in S.FOUR: X_docs = X.docs(p); eq([k for c in all4[p] for k in c['args'] if re.fullmatch(r'--?[a-z-]+', k) and not re.search(r'(?<![\w-])' + re.escape(k) + r'(?![\w-])', X_docs)], [], f'ключи {p} есть в справке')


class Box:
    """Заглушка раннера: эхо; образ one отвечает иначе на случай 900; случай 901 в образе one не повторяется."""
    def cases(self, image, ws, job, timeout=0):
        r = []
        for c in job['cases']: out = c['id'] + (' иначе' if image == 'one' and c['id'] == '900' else '') + (job['env']['PYTHONHASHSEED'] if image == 'one' and c['id'] == '901' else ''); r.append({'id': c['id'], 'out': S.enc(out), 'code': 0, 'err': '', 'ms': 1, 'timeout': False})
        return r


case = lambda i, **k: {'id': i, 'kind': 'x', 'args': [i], 'stdin': None, 'files': {}, 'stdout': S.enc(i), 'code': 0, **k}
with tempfile.TemporaryDirectory() as t:
    os.makedirs(t + '/in'); open(t + '/in/remarshal.json.xz', 'wb').write(lzma.compress(json.dumps({'открытые': [case('001'), case('096')], 'закрытые': [case('002'), case('092')], 'запас': [case('003')]}).encode())); rep = S.main(t + '/in', t + '/out', Box(), ('remarshal',))['remarshal']
    a, b = (J.load_set(f'{t}/out/{e}/sets/remarshal.json.xz') for e in ('exact', 'rule')); eq([len(a['открытые']), len(a['закрытые'])], [1 + 10, 1 + 39], 'случаев: 096 и 092 убраны, 901 выпал'); eq([c['id'] for k in ('открытые', 'закрытые') for c in a[k]], [c['id'] for k in ('открытые', 'закрытые') for c in b[k]], 'входы ветвей одни')
    eq((rep['открытые']['ответ зависит от ветви'], rep['закрытые']['ответ зависит от ветви'], rep['ответ первой ветви не тот, что в пилоте'], [x['id'] for x in rep['выпали']['правило']]), (1, 0, [], ['901']), 'счёт отличий')
import loader_check as LC      # noqa: E402
a = {'out': S.enc('1'), 'code': 0, 'timeout': False}; eq([c['id'] for c in LC.differ([case('1'), case('2'), case('3'), case('4')], [{'id': '1', **a}, {'id': '2', **a}, {'id': '3', **a, 'out': S.enc('3'), 'code': 1}, {'id': '4', **a, 'out': S.enc('4'), 'timeout': True}])], ['2', '3', '4'], 'другой ответ, другой код, зависание')
# меры: в общей библиотеке функции one (3 строки, обе команды), two (2 строки, одна), keys (2 строки, args у обоих читателей, обе команды), flags (фильтр пилота)
files = {'common/a.py': 'def one(x):\n    y = x\n    return y\n\ndef two(x):\n    return x\n\ndef keys(v):\n    return v\n\ndef flags(p):\n    p.add_argument("-x")\n', 'commands/p.py': 'from common.a import one\ndef main():\n    one(1)\n', 'commands/q.py': 'x = 1\n', 'BODY.md': '#'}
name = {'one': 1, 'two': 5, 'keys': 8, 'flags': 11}; enter = lambda *f: [['/work/body/common/a.py', name[x], x] for x in f]; tr = {'функции': {'/work/body/common/a.py': [[1, 'one', [2, 3]], [5, 'two', [6]], [8, 'keys', [9]], [11, 'flags', [12]]], '/work/body/commands/p.py': [[2, 'main', [3]]]}, 'команды': {'p': {'вошла': enter('one', 'keys', 'flags') + [['/work/body/commands/p.py', 2, 'main']], 'строки': [['/work/body/common/a.py', i] for i in (2, 3, 9, 12)] + [['/work/body/commands/p.py', 3]], 'верно': 1.0}, 'q': {'вошла': enter('one', 'two', 'keys', 'flags'), 'строки': [['/work/body/common/a.py', i] for i in (2, 6, 9, 12)], 'верно': 1.0}}}
ids = {x['имя']: x['id'] for x in M.T.functions(M.py(files))}; lab = lambda k: {ids['one']: 'yaml-in', ids['two']: 'walk', ids['keys']: k, ids['flags']: 'args', ids['main']: 'convert'}
x = M.body(files, tr, [lab('args'), lab('args')]); eq((x['мера 1'], x['строк общей библиотеки'], x['по строкам'], x['строк в функциях'], x['строк кода']), (3 / 5, 5, 1 / 3, 11, 13), 'мера 1 без ключей'); eq((x['мера 1, фильтр пилота'], x['мера 1 со всеми функциями']), (5 / 7, 7 / 9), 'мера 1 шире'); eq(x['всё тело, по строкам'], 3 / 6, 'всё тело'); eq(x['общие функции'], [['a.py:one', 3, 2]], 'какие общие')
# главная: исполнимые строки one (2), two (1), main (1); общая - одна строка one из четырёх; по функциям - 3 строки из 7
eq((x['главная'], x['главная, по функциям'], x['строк без ключей']), (1 / 4, 3 / 7, 7), 'главная мера без ключей по всему телу')
# дела YAML: одна функция one - 2 исполнимые строки, общая из них одна; обе команды читают через неё, пишет YAML - никто. Если дело сделать один раз, останутся две её строки, и обе станут общими
eq((x['дела YAML'], x['дела YAML, по читателям'], x['дела YAML, исполнимых строк'], x['программ у самой общей функции']), (1 / 2, [1 / 2] * 2, [2, 2], {'читает': 2, 'пишет': 0}), 'дела YAML'); eq([q['главная, если слить чтение и запись YAML'] for q in x['читатели']], [2 / 4] * 2, 'слить YAML')
none = M.body(files, tr, [{**lab('args'), ids['one']: 'walk'}] * 2); eq((none['дела YAML'], none['дела YAML, исполнимых строк']), (None, [0, 0]), 'YAML в теле не нашли'); part = M.body(files, tr, [lab('args'), {**lab('args'), ids['two']: 'yaml-out'}]); eq((part['дела YAML, по читателям'], round(part['дела YAML'], 9), part['программ у самой общей функции']), ([1 / 2, 1 / 3], round(5 / 12, 9), {'читает': 2, 'пишет': 0}), 'читатели разошлись о YAML')
# метки: yaml-in и walk нужны двум программам, convert - одной; повторов нет: общее дело 5 из 7, если слить - столько же
eq([(round(q['общее дело'], 6), q['повторы']) for q in x['читатели']], [(round(sum(l for j, l in (('yaml-in', 3), ('walk', 2), ('convert', 2)) if j in M.C.shared('yaml', 'строго')) / 7, 6), 0.0)] * 2, 'потолок по меткам')
twin = {**files, 'common/b.py': files['common/a.py'].replace('def two', 'def three').split('def keys')[0].split('def three')[0]}      # вторая такая же one: её зовёт только q - повтор
t2 = json.loads(json.dumps(tr)); t2['функции']['/work/body/common/b.py'] = [[1, 'one', [2, 3]]]; t2['команды']['q']['вошла'].append(['/work/body/common/b.py', 1, 'one']); i2 = {(y['файл'], y['имя']): y['id'] for y in M.T.functions(M.py(twin))}; l2 = {i2['common/a.py', 'one']: 'yaml-in', i2['common/b.py', 'one']: 'yaml-in', i2['common/a.py', 'two']: 'cfn', i2['common/a.py', 'keys']: 'args', i2['common/a.py', 'flags']: 'args', i2['commands/p.py', 'main']: 'cfn'}
y = M.body(twin, t2, [l2, l2]); t3 = json.loads(json.dumps(t2)); t3['команды']['q']['строки'] = [z for z in t3['команды']['q']['строки'] if z != ['/work/body/common/a.py', 2]] + [['/work/body/common/b.py', 2], ['/work/body/common/b.py', 3]]; z = M.body(twin, t3, [l2, l2]); eq((z['главная'], z['дела YAML'], [round(q['главная, если слить чтение и запись YAML'], 9) for q in z['читатели']]), (0.0, 0.0, [round(2 / 4, 9)] * 2), 'две одинаковые функции чтения, каждая у своей команды: слить - останется одна, общая')
eq((y['строк без ключей'], {k: v for k, v in y['читатели'][0].items() if not k.startswith('главная')}), (10, {'общее дело': 6 / 10, 'повторы': 0.0, 'если слить': 6 / 10}), 'повтор у той же команды q остаётся её самой длинной реализацией')      # q держит обе по 3 строки: самая длинная реализация - обе её функции вместе
x = M.body(files, tr, [lab('args'), lab('walk')]); eq((x['мера 1'], x['мера 1, args хотя бы у одного']), (5 / 7, 3 / 5), 'читатели разошлись'); eq((x['главная'], x['главная, args хотя бы у одного']), (2 / 5, 1 / 4), 'главная: ключи по согласию двух читателей'); eq(M.body(files, tr, [])['мера 1'], 5 / 7, 'без меток - фильтр пилота')
# склейка: две программы в одной функции через «если» - функция общая, строки нет, кроме самого «если»
glue = {'common/g.py': 'def g(k):\n    if k:\n        return 1\n    return 2\n', 'commands/p.py': '', 'commands/q.py': ''}; tg = {'функции': {'/work/body/common/g.py': [[1, 'g', [2, 3, 4]]]}, 'команды': {'p': {'вошла': [['/work/body/common/g.py', 1, 'g']], 'строки': [['/work/body/common/g.py', 2], ['/work/body/common/g.py', 3]], 'верно': 1.0}, 'q': {'вошла': [['/work/body/common/g.py', 1, 'g']], 'строки': [['/work/body/common/g.py', 2], ['/work/body/common/g.py', 4]], 'верно': 1.0}}}
x = M.body(glue, tg, []); eq((x['главная'], x['главная, по функциям']), (1 / 3, 1.0), 'склейка видна по строкам')
# слова о разнице: шесть исходов правила; у просьбы прирост должен быть виден и по всем строкам, с разбором ключей
eq([M.reading({'точка': a, 'от': b, 'до': c}, 8.0) for a, b, c in ((9, 1, 17), (5, 1, 9), (4, 1, 7), (2, -2, 6), (5, -4, 14), (-4, -7, -1), (3, None, None))], ['крупный прирост', 'прирост есть, крупный ли - не решено', 'прирост есть, но не крупный', 'крупного прироста нет', 'не решено', 'стало меньше', 'не решено'], 'правило чтения'); eq((M.reading({'точка': 29, 'от': 9, 'до': 49}, M.BIG['свобода']), M.reading({'точка': 31, 'от': 9, 'до': 49}, M.BIG['свобода']), M.BIG), ('прирост есть, крупный ли - не решено', 'крупный прирост', {'просьба': 8.0, 'свобода': 30.0}), 'порог свободы')
up, flat, down, none = ({'точка': a, 'от': b, 'до': c} for a, b, c in ((9, 1, 17), (1, -2, 4), (-4, -7, -1), (3, None, None))); eq([M.checked(a, b, 8.0) for a, b in ((up, up), (up, flat), (up, none), (flat, flat), (down, up), (none, up))], ['крупный прирост', 'не решено: по всем строкам, с разбором ключей, прироста не видно', 'не решено: по всем строкам, с разбором ключей, прироста не видно', 'крупного прироста нет', 'стало меньше', 'не решено'], 'оговорка про все строки')
g = M.gap({1: 1.0, 2: 2.0, 3: 3.0}, {1: 3.0, 2: 5.0, 3: 4.0}, True); eq([round(v, 6) for v in (g['точка'], g['от'], g['до'])], [2.0, round(2 - 2.920 * 1 / math.sqrt(3), 6), round(2 + 2.920 / math.sqrt(3), 6)], 'парный интервал'); g = M.gap({1: 1.0, 2: 3.0}, {1: 4.0, 2: 6.0}, False); eq([round(v, 6) for v in (g['точка'], g['от'])], [3.0, round(3 - 2.920 * math.sqrt(2), 6)], 'непарный интервал'); eq(M.gap({1: 1.0}, {1: 2.0, 2: 9.0}, True)['от'], None, 'одна пара - без интервала'); eq(M.gap({1: 1.0}, {1: 2.0}, False)['от'], None, 'по одному телу - без интервала'); g = M.gap({1: 1.0, 2: 3.0}, {1: 4.0}, False); eq((g['степеней'], round(g['от'], 6)), (1, round(2 - 6.314 * math.sqrt(2 * 1.5), 6)), 'два тела и одно')
eq((M.gap({1: 1.0, 2: 3.0, 3: None}, {1: 4.0, 2: 6.0}, False)['точка'], M.gap({1: None}, {1: 2.0}, False)['точка'], M.gap({1: 1.0}, {2: 2.0}, True)['точка']), (3.0, None, None), 'тело без нужных строк в счёт не идёт')
# деньги: предел задания записан заранее; пока траты не вернулись, истраченным считается весь предел
import spent as SP      # noqa: E402
eq([SP.allowed(*x)[0] for x in (('b', 3.2, {}, {'b': 3.2}), ('b', 3.2, {}, {}), ('b', 3.2, {}, {'b': 3.0}), ('b', 3.2, {'b': 1.0}, {'b': 3.2}), ('c', 1.0, {}, {'b': 3.2, 'c': 1.0}), ('c', 1.0, {'b': 2.1}, {'b': 3.2, 'c': 1.0}), ('c', 1.2, {'b': 2.1}, {'b': 3.2, 'c': 1.2}), ('c', 1.0, {'a': 2.5}, {'c': 1.0}))], [True, False, False, False, False, True, False, False], 'счётчик трат')
# слово автора: отпечаток держит просьбы, эталон, наборы и список; лишнее слово в любом из них - отказ
import approval as AP      # noqa: E402
plan = '# План\n⟦⟧\n## 3. Список\n| строка |\n## 4. Мера\nпрочее\n'; key = AP.fingerprint(plan); full = plan.replace('⟦⟧', key); word = {'слова': 'да', 'тел': 5, 'отпечаток': key}; eq((AP.check(full, word), AP.fingerprint(full.replace('прочее', 'другое'))), (5, key), 'утверждено')
eq([isinstance(AP.check(*x), str) for x in ((full, None), (full, {**word, 'слова': ' '}), (full, {**word, 'тел': 4}), (full.replace('| строка |', '| другая |'), word), (plan, word), (full, {**word, 'отпечаток': 'x'}))], [True] * 6, 'не утверждено'); old = R.RULES['правило']; R.RULES['правило'] = old + ' '; eq(isinstance(AP.check(full, word), str), True, 'просьба изменилась'); R.RULES['правило'] = old
m = M.masks([f'{b}-r{i}' for b in ('exact', 'rule') for i in range(1, 6)]); eq((len(set(m.values())), m == M.masks(sorted(m, reverse=True))), (10, True), 'номера тел'); print(f'второй шаг: {n} проверок прошли')
