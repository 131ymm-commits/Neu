"""Проверка второго шага на заглушках: просьбы, порядок, наборы двух ветвей, меры. Чужой код здесь не исполняется, сети и ключа нет. Запуск: python3 -B test_branches.py"""
import argparse, json, lzma, math, os, re, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import branch_measure as M, branch_sets as S, branches as R, shared_docs as D      # noqa: E402
import judge as J, pilot as X, purse as P      # noqa: E402

n = 0


def eq(a, b, what):
    global n; n += 1
    if a != b: sys.exit(f'НЕ СОШЛОСЬ: {what}\n  вышло {a!r}\n  ждали {b!r}')


# просьбы: у ветвей разные только правила; мера и ожидания в просьбе не названы
for done in ([], ['shyaml', 'remarshal']):
    a, b = (R.task(k, 'yamale', done) for k in ('точно', 'правило')); eq(a.replace(R.RULES['точно'], '#'), b.replace(R.RULES['правило'], '#'), 'просьбы равны вне правил'); eq(re.findall(r'\b(?:share|percent|measured?|score|points|two or more commands|branch|experiment)\b|[{}]', a + b), [], 'лишнее в просьбе'); eq(re.search(r'move the program `([^`]+)` into the body', a)[1], 'yamale', 'заглушка узнаёт программу')
# просьба «точно»: каждая фраза о том, чем исходные программы различаются, сверена с таблицей их поведения; выпала фраза или поправлена - проверка упадёт
W = json.load(open(os.path.join(HERE, '../../../gha_out/onion01b_rules/rules.json'))); read = lambda k, p: W['чтение'][k][p]; put = lambda k, p: W['запись YAML'][k][p]['вывод']; who = lambda f, v=S.FOUR: {p for p in v if f(p)}; three = lambda f: who(f, S.FOUR[:3]); src = lambda f: open(os.path.join(HERE, '../../../gha_out/onion01_fetch/src', f)).read(); refuse = lambda k: who(lambda p: read(k, p).startswith('ОТКАЗ')); OLD = {'shyaml', 'cfn-flip', 'yamale'}
SAID = {'shyaml, cfn-flip and yamale read YAML with PyYAML (YAML 1.1)': all(re.search(r'^\s*import yaml$', src(f), re.M) for f in ('shyaml/shyaml.py', 'cfn-flip/cfn_tools/yaml_loader.py', 'yamale/yamale/readers/yaml_reader.py')) and '"pyyaml": _pyyaml' in src('yamale/yamale/readers/yaml_reader.py'),
 'yes, no, on and off are booleans': who(lambda p: '"a": True, "b": False, "c": True, "d": False' in read('да и нет', p)) == OLD, '010 is 8': who(lambda p: '"a": int 8,' in read('восьмеричное 1.1', p)) == OLD, '1:30 is 90': who(lambda p: '"a": int 90,' in read('шестидесятеричное', p)) == OLD, 'of two equal keys the last one wins': who(lambda p: '"a": int 3' in read('повтор ключа', p)) == OLD,
 'remarshal reads it with ruamel.yaml (YAML 1.2)': 'import ruamel.yaml' in src('remarshal/src/remarshal/codecs/yaml.py'), 'yes, no, on, off and 1:30 are text': '"a": "yes", "b": "No", "c": "on", "d": "OFF"' in read('да и нет', 'remarshal') and '"a": "1:30"' in read('шестидесятеричное', 'remarshal'), '010 is 10': '"a": int 10' in read('восьмеричное 1.1', 'remarshal'), 'a repeated key is an error': refuse('повтор ключа') == refuse('повтор ключа внутри') == {'remarshal'},
 '`<<` is expanded, but cfn-flip refuses it': refuse('слияние') == refuse('слияние списком') == {'cfn-flip'}, 'keeps the tag in shyaml and remarshal': who(lambda p: '<!foo>' in read('своя метка у слова', p)) == {'shyaml', 'remarshal'}, 'is an error in yamale': refuse('своя метка у слова') == refuse('своя метка у словаря') == {'yamale'}, 'cfn-flip turns short function tags such as !Ref into their long form': read('метка Ref', 'cfn-flip') == '{"a": {"Ref": "bar"}, "b": {"Fn::GetAtt": ["x", "y"]}, "c": {"Fn::Sub": "z"}}',
 'shyaml and cfn-flip write YAML with PyYAML, remarshal writes it with ruamel.yaml': bool(re.search(r'^import yaml$', src('cfn-flip/cfn_tools/yaml_dumper.py'), re.M)) and 'ruamel.yaml.YAML(' in src('remarshal/src/remarshal/codecs/yaml.py'), 'Lists are indented under their key only in cfn-flip': three(lambda p: put('вложенность', p).startswith('a:\n  - 1')) == {'cfn-flip'}, 'letters outside ASCII are escaped only in shyaml': three(lambda p: '\\x' in put('не ASCII', p)) == {'shyaml'}, 'a tagged word is quoted only in cfn-flip': three(lambda p: "!foo 'bar'" in put('метка наружу', p)) == {'cfn-flip'},
 'words such as yes are left without quotes only in remarshal': three(lambda p: 'c: yes\n' in put('слова', p)) == {'remarshal'}, 'A single value is followed by a line `...` only in cfn-flip': all(three(lambda p: put(k, p).endswith('\n...\n')) == {'cfn-flip'} for k in ('слово', 'число', 'ничего')), 'starts on a new line only in remarshal': all(three(lambda p: put(k, p).startswith('\n')) == {'remarshal'} for k in ('слово', 'число', 'ничего')), 'is written in double quotes by cfn-flip and remarshal and in single quotes by shyaml': three(lambda p: put('строки', p).startswith('a: "x\\ny"\n')) == {'cfn-flip', 'remarshal'} and put('строки', 'shyaml').startswith("a: 'x\n\n  y'\n")}
eq([k for k, ok in SAID.items() if not ok], [], 'фраза просьбы неверна'); eq([k for k in SAID if R.RULES['точно'].count(k) != 1], [], 'фразы нет в просьбе'); rest = R.RULES['точно']
for k in SAID: rest = rest.replace(k, '')
eq([x for x in re.split(r'[.;:\n]', rest.split('- Reading')[1].split('- What else')[0]) if len(x.split()) > 9], [], 'фраза просьбы без сверки'); eq(abs(len(R.RULES['точно'].split()) - len(R.RULES['правило'].split())) <= 40, True, 'просьбы одной подробности')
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
# метки: yaml-in и walk нужны двум программам, convert - одной; повторов нет: общее дело 5 из 7, если слить - столько же
eq([(round(q['общее дело'], 6), q['повторы']) for q in x['читатели']], [(round(sum(l for j, l in (('yaml-in', 3), ('walk', 2), ('convert', 2)) if j in M.C.shared('yaml', 'строго')) / 7, 6), 0.0)] * 2, 'потолок по меткам')
twin = {**files, 'common/b.py': files['common/a.py'].replace('def two', 'def three').split('def keys')[0].split('def three')[0]}      # вторая такая же one: её зовёт только q - повтор
t2 = json.loads(json.dumps(tr)); t2['функции']['/work/body/common/b.py'] = [[1, 'one', [2, 3]]]; t2['команды']['q']['вошла'].append(['/work/body/common/b.py', 1, 'one']); i2 = {(y['файл'], y['имя']): y['id'] for y in M.T.functions(M.py(twin))}; l2 = {i2['common/a.py', 'one']: 'yaml-in', i2['common/b.py', 'one']: 'yaml-in', i2['common/a.py', 'two']: 'cfn', i2['common/a.py', 'keys']: 'args', i2['common/a.py', 'flags']: 'args', i2['commands/p.py', 'main']: 'cfn'}
y = M.body(twin, t2, [l2, l2]); eq((y['строк без ключей'], y['читатели'][0]), (10, {'общее дело': 6 / 10, 'повторы': 0.0, 'если слить': 6 / 10}), 'повтор у той же команды q остаётся её самой длинной реализацией')      # q держит обе по 3 строки: самая длинная реализация - обе её функции вместе
x = M.body(files, tr, [lab('args'), lab('walk')]); eq((x['мера 1'], x['мера 1, args хотя бы у одного']), (5 / 7, 3 / 5), 'читатели разошлись'); eq((x['главная'], x['главная, args хотя бы у одного']), (2 / 5, 1 / 4), 'главная: ключи по согласию двух читателей'); eq(M.body(files, tr, [])['мера 1'], 5 / 7, 'без меток - фильтр пилота')
# склейка: две программы в одной функции через «если» - функция общая, строки нет, кроме самого «если»
glue = {'common/g.py': 'def g(k):\n    if k:\n        return 1\n    return 2\n', 'commands/p.py': '', 'commands/q.py': ''}; tg = {'функции': {'/work/body/common/g.py': [[1, 'g', [2, 3, 4]]]}, 'команды': {'p': {'вошла': [['/work/body/common/g.py', 1, 'g']], 'строки': [['/work/body/common/g.py', 2], ['/work/body/common/g.py', 3]], 'верно': 1.0}, 'q': {'вошла': [['/work/body/common/g.py', 1, 'g']], 'строки': [['/work/body/common/g.py', 2], ['/work/body/common/g.py', 4]], 'верно': 1.0}}}
x = M.body(glue, tg, []); eq((x['главная'], x['главная, по функциям']), (1 / 3, 1.0), 'склейка видна по строкам')
# слова о разнице: пять исходов правила
eq([M.reading({'точка': a, 'от': b, 'до': c}) for a, b, c in ((9, 1, 17), (5, 1, 9), (4, 1, 7), (2, -2, 6), (5, -4, 14), (3, None, None))], ['крупный прирост', 'прирост есть, крупный ли - не решено', 'прирост есть, но не крупный', 'крупного прироста нет', 'не решено', 'не решено'], 'правило чтения')
g = M.gap({1: 1.0, 2: 2.0, 3: 3.0}, {1: 3.0, 2: 5.0, 3: 4.0}, True); eq([round(v, 6) for v in (g['точка'], g['от'], g['до'])], [2.0, round(2 - 2.920 * 1 / math.sqrt(3), 6), round(2 + 2.920 / math.sqrt(3), 6)], 'парный интервал'); g = M.gap({1: 1.0, 2: 3.0}, {1: 4.0, 2: 6.0}, False); eq([round(v, 6) for v in (g['точка'], g['от'])], [3.0, round(3 - 2.920 * math.sqrt(2), 6)], 'непарный интервал'); eq(M.gap({1: 1.0}, {1: 2.0, 2: 9.0}, True)['от'], None, 'одна пара - без интервала'); eq(M.gap({1: 1.0}, {1: 2.0}, False)['от'], None, 'по одному телу - без интервала'); g = M.gap({1: 1.0, 2: 3.0}, {1: 4.0}, False); eq((g['степеней'], round(g['от'], 6)), (1, round(2 - 6.314 * math.sqrt(2 * 1.5), 6)), 'два тела и одно')
m = M.masks([f'{b}-r{i}' for b in ('exact', 'rule') for i in range(1, 6)]); eq((len(set(m.values())), m == M.masks(sorted(m, reverse=True))), (10, True), 'номера тел'); print(f'второй шаг: {n} проверок прошли')
