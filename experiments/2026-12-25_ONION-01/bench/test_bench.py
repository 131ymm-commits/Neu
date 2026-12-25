"""Проверки стенда без Docker и без сети: счётчик трат, цикл агента, договор API, судья, правка файлов, счёт строк. Запуск: python3 -I -B test_bench.py"""
import base64, json, os, shutil, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agent as A, box as B, judge as J, purse as P, stub

H, S = 'claude-haiku-5-5', 'claude-sonnet-5-6'; ok = 0


def eq(a, b, what):
    global ok
    if a != b: raise SystemExit(f'НЕ СОШЛОСЬ {what}: {a!r} != {b!r}')
    ok += 1


def near(a, b, what): eq(abs(a - b) < 1e-12, True, f'{what}: {a} {b}')


# --- счётчик трат: цены руками
near(P.cost(H, {'input_tokens': 1000, 'cache_creation_input_tokens': 2000, 'cache_read_input_tokens': 3000, 'output_tokens': 4000}), (1000 * .1 + 2000 * .125 + 3000 * .01 + 4000 * .5) / 1e6, 'цена Haiku')
near(P.cost(H, {'cache_read_input_tokens': 100_001, 'output_tokens': 10}), (100_001 * .05 + 10 * 2.5) / 1e6, 'цена Haiku за порогом 100 тыс.')
near(P.cost(H, {'cache_read_input_tokens': 100_000, 'output_tokens': 10}), (100_000 * .01 + 10 * .5) / 1e6, 'цена Haiku на пороге')
near(P.cost(S, {'input_tokens': 1000, 'cache_creation_input_tokens': 2000, 'cache_read_input_tokens': 300_000, 'output_tokens': 4000}), (1000 * 2 + 2000 * 2.5 + 300_000 * .1 + 4000 * 10) / 1e6, 'цена Sonnet')
near(P.worst(H, 1000, 16_000), (1000 * .125 + 16_000 * .5) / 1e6, 'худшая цена Haiku'); near(P.worst(H, 100_001, 16_000), (100_001 * .625 + 16_000 * 2.5) / 1e6, 'худшая цена Haiku за порогом'); near(P.worst(S, 1000, 16_000), (1000 * 2.5 + 16_000 * 10) / 1e6, 'худшая цена Sonnet')
p = P.Purse(1.0); p.hold(.6)
try: p.hold(.5); eq('пропустил', 'остановил', 'резерв двух вызовов сразу')
except P.Broke: ok += 1
p.settle(.6, .1, 'a', 'вызов'); p.hold(.9); p.settle(.9, .9, 'b', 'связь'); near(p.spent, 1.0, 'потрачено'); near(p.held, 0, 'в полёте')
try: p.hold(1e-6); eq('пропустил', 'остановил', 'предел')
except P.Broke: ok += 1


f = tempfile.mktemp(); p = P.Purse(2, f); p.hold(.5); p.settle(.5, .25, 'кто', 'вызов', {'input_tokens': 7}); p.hold(1.75); j = json.load(open(f)); os.unlink(f)
eq((j['предел'], j['потрачено'], j['вызовов'], [(r['кто'], r['вид'], r['цена'], r['резерв'], r['usage']) for r in j['строки']]), (2.0, .25, 1, [('кто', 'вызов', .25, .5, {'input_tokens': 7})]), 'файл счётчика')


# --- цикл агента на заглушке: подставной план вместо настоящих заданий
class Fake(stub.Client):
    def __init__(self, scenario, steps): super().__init__(scenario); self.steps = steps

    def plan(self, task): return [list(x) for x in self.steps]


def go(scenario, steps, tools=None, limit=5.0, **k):
    purse = P.Purse(limit); log = []
    t = {'bash': lambda i: (log.append(i['command']) or 'ok', False), 'run_checks': lambda i: ('1 of 1', False), 'str_replace_based_edit_tool': lambda i: ('', False)} if tools is None else tools
    r = A.run(Fake(scenario, steps), purse, H, 'проба', 'задание', t, sleep=lambda s: None, **k); return r, purse, log


b = lambda c: ('bash', {'command': c})
r, u, log = go('good', [[b('a')], [b('b'), b('c')], [('run_checks', {})]]); eq((r['конец'], log, r['инструменты']), ('модель закончила', ['a', 'b', 'c'], {'bash': 3, 'run_checks': 1}), 'обычный прогон')
near(r['цена'], u.spent, 'цена прогона и кошелёк'); eq(all(x['резерв'] >= x['цена'] for x in u.rows), True, 'резерв не ниже цены'); eq('подпись' in json.dumps(r, ensure_ascii=False), False, 'подписи размышлений не записаны')
r, u, log = go('good', [[b('a')]] * 9, max_calls=3); eq((r['конец'], len(log)), ('предел вызовов инструментов', 3), 'предел вызовов')
r, u, log = go('good', [[b('a'), b('b')]] * 9, max_calls=3); eq((r['конец'], len(log)), ('предел вызовов инструментов', 3), 'предел вызовов внутри одного ответа')
r, u, log = go('good', [[b('x' * 3000)]] * 400, max_calls=10 ** 6, max_cost=.05); eq(r['конец'], 'предел цены прогона', 'предел цены'); eq(r['цена'] < .05 + P.worst(H, 0, 16000), True, 'предел цены не пробит')
r, u, log = go('good', [[b('x' * 60000)]] * 400, max_calls=10 ** 6, max_cost=5); eq(r['конец'], 'предел контекста', 'предел контекста'); eq(max(sum(c[k] for k in P.FIELDS[:3]) for c in r['вызовы']) < 100_000, True, 'за порог цены не вышел')
r, u, log = go('good', [[b('a')]] * 200, max_calls=10 ** 6, limit=.0095); eq(r['конец'], 'кошелёк', 'кошелёк'); eq(0 < u.spent <= .0095, True, 'кошелёк не пробит')
class Tight(Fake): per = 1
u = P.Purse(9); long = lambda i: ('ю' * 6000, False); r = A.run(Tight('good', [[b('к' * 500), b('b'), ('run_checks', {})] for _ in range(6)]), u, H, 'п', 'зад' * 900, {'bash': long, 'run_checks': lambda i: ('', False)}, max_calls=999, max_cost=9, max_context=10 ** 9, sleep=None)
eq((r['конец'], all(x['резерв'] >= x['цена'] for x in u.rows), min(x['резерв'] - P.worst(H, sum(x['usage'][k] for k in P.FIELDS[:3]), 16_000) for x in u.rows) >= 0), ('модель закончила', True, True), 'резерв по входу не ниже настоящего при токене на байт')
class Wait(stub.RateLimitError): response = stub.Obj(headers={'retry-after': '7'})
class Once(Fake):
    def create(self, **k):
        if not self.calls: self.calls = 1; raise Wait('подождать')
        return super().create(**k)
z = []; r = A.run(Once('good', [[b('a')]]), P.Purse(9), H, 'п', 'з', {'bash': lambda i: ('ok', False)}, sleep=z.append); eq((r['конец'], z), ('модель закончила', [7.0]), 'ждать, сколько велел сервер')
r, u, log = go('refusal', []); eq((r['конец'], len(r['вызовы'])), ('отказ модели', 1), 'отказ')
r, u, log = go('cut', [[b('a')]]); eq((r['конец'], log, [c['стоп'] for c in r['вызовы']]), ('модель закончила', ['a'], ['max_tokens', 'max_tokens', 'tool_use', 'end_turn']), 'обрезанный ответ')
r, u, log = go('errors', [[b(str(i))] for i in range(12)]); eq((r['конец'], len(log)), ('модель закончила', 12), 'сбои связи'); eq({x['вид'] for x in u.rows}, {'вызов', 'занято', 'сбой', 'связь'}, 'виды сбоев')
near(sum(x['цена'] for x in u.rows if x['вид'] in ('сбой', 'связь')), sum(x['резерв'] for x in u.rows if x['вид'] in ('сбой', 'связь')), 'неизвестная плата записана по худшей цене'); near(sum(x['цена'] for x in u.rows if x['вид'] == 'занято'), 0, 'занято - без платы')
near(r['цена'], sum(x['цена'] for x in u.rows if x['вид'] == 'вызов'), 'в цену прогона сбои не входят')
r, u, log = go('badreq', []); eq((r['конец'], u.spent), ('сбой API', 0.0), 'ошибка запроса')
r, u, log = go('good', [[('nosuch', {}), ('bash', {})]]); eq([x['is_error'] for x in r['переписка'][3]['content']], [True, True], 'неизвестный инструмент и пустой вход')

# --- инструменты внутри песочницы (без контейнера)
box = B.Local(); w = tempfile.mkdtemp(prefix='onion-test-')
try:
    n = box.start('libs', w)
    eq(box.sh(n, 'echo a; cd /; exit 3'), {'code': 3, 'late': False, 'text': 'a\n', 'size': 2}, 'команда и код'); eq(box.sh(n, 'pwd')['text'], '/\n', 'каталог хранится'); box.sh(n, f'cd {w}')
    x = box.sh(n, 'sleep 5', timeout=1); eq((x['code'], x['late']), (124, True), 'время вышло'); x = box.sh(n, "head -c 50000 /dev/zero | tr '\\0' x"); eq(('characters cut' in x['text'], x['size'], len(x['text']) < 12100), (True, 50000, True), 'длинный вывод режется')
    e = lambda **q: box.edit(n, q); f = w + '/d/a.py'
    eq(e(command='create', path=f, file_text='a\nb\nb\n')['ok'], True, 'создать'); eq(e(command='str_replace', path=f, old_str='b', new_str='c')['ok'], False, 'замена не единственного')
    eq((e(command='str_replace', path=f, old_str='a\n', new_str='z\n')['ok'], open(f).read()), (True, 'z\nb\nb\n'), 'замена'); eq((e(command='insert', path=f, insert_line=1, insert_text='y\n')['ok'], open(f).read()), (True, 'z\ny\nb\nb\n'), 'вставка')
    eq((e(command='insert', path=f, insert_line=0, insert_text='q')['ok'], open(f).read()), (True, 'q\nz\ny\nb\nb\n'), 'вставка в начало'); eq(e(command='str_replace', path=f, old_str='', new_str='c')['ok'], False, 'пустая замена')
    eq(e(command='view', path=f, view_range=[2, 3])['text'], '     2\tz\n     3\ty', 'просмотр части'); eq(e(command='view', path=w + '/нет')['ok'], False, 'нет файла'); eq(e(command='create', path=f)['ok'], False, 'нет параметра'); eq('d/a.py' in e(command='view', path=w)['text'], True, 'просмотр папки')
    # --- судья
    b64 = lambda s: base64.b64encode(s.encode()).decode(); case = lambda i, a, o, c, files={}, stdin=None: {'id': i, 'kind': 'k', 'args': a, 'stdin': None if stdin is None else b64(stdin), 'files': {k: b64(v) for k, v in files.items()}, 'stdout': b64(o), 'code': c}
    open(w + '/p.py', 'w').write("import sys,os,time\na=sys.argv[1]\nif a=='sleep': time.sleep(9)\nif a=='file': print(open('x/y.txt').read(),end='')\nelif a=='in': print(sys.stdin.read()[::-1])\nelif a=='code': sys.exit(4)\nelse: print(a); print('ошибка',file=sys.stderr)\n")
    cs = [case('0', ['file'], 'да\n', 0, {'x/y.txt': 'да\n'}), case('1', ['in'], 'cba\n', 0, stdin='abc'), case('2', ['code'], '', 4), case('3', ['эхо'], 'эхо\n', 0), case('4', ['эхо'], 'эхо', 0), case('5', ['эхо'], 'эхо\n', 1), case('6', ['sleep'], '', 0), case('7', ['in'], '\n', 0)]
    res = J.run(box, 'libs', w, [sys.executable, '/work/p.py'], cs, timeout=1); eq([r['ok'] for r in res], [True, True, True, True, False, False, False, True], 'судья'); rep = J.report('p', cs, res)
    eq([k in rep for k in ('p: 5 of 8 examples pass', 'failing: 4, 5, 6', 'only in line endings or in the final newline', 'exit code 0, expected 1', 'stopped after the time limit')], [True] * 5, 'отчёт о промахах')
    eq('EXPECTED' in json.dumps([J.bare(c) for c in cs]) or 'stdout' in J.bare(cs[0]), False, 'в контейнер уходит только вход'); ex = J.examples(cs, 'p'); eq(('\\ no newline at end' in ex, '< STDIN' in ex, '--- FILE x/y.txt' in ex), (True, True, True), 'файл примеров')
    eq(('--- your stderr (end)\nошибка' in rep, '--- STDIN\nabc' in ex, rep.count('expected stdout')), (True, True, 0), 'отчёт: stderr, вход, нет разницы там, где вывод совпал')
    c = [case('х', ['эхо'], 'иное\n', 0)]; rep = J.report('p', c, J.run(box, 'libs', w, [sys.executable, '/work/p.py'], c)); eq(('-иное' in rep, '+эхо' in rep, 'exit code 0, expected 0' in rep), (True, True, True), 'отчёт: разница вывода')
    eq(J.text(b64('x' * 100), 10), 'x' * 10 + '... [90 more characters]', 'длинный текст режется и об этом сказано'); c = [case(str(i), ['эхо'], 'нет\n', 0) for i in range(5)]
    eq(J.report('p', c, J.run(box, 'libs', w, [sys.executable, '/work/p.py'], c)).count('===== '), 3, 'подробно - первые три промаха')
    os.makedirs(w + '/lib/common'); open(w + '/lib/common/__init__.py', 'w').write("X = 'орган'\n"); open(w + '/q.py', 'w').write('from common import X\nprint(X)\n'); c = [case('0', [], 'орган\n', 0)]
    eq([J.run(box, 'libs', w, [sys.executable, '/work/q.py'], c, z)[0]['ok'] for z in ('/work/lib', '')], [True, False], 'PYTHONPATH доходит до судимой команды')
    many = [case(str(i), ['эхо'], 'эхо\n', 0) for i in range(30)]; eq(all(r['ok'] for r in J.run(box, 'libs', w, [sys.executable, '/work/p.py'], many)), True, 'тридцать обычных случаев подряд')
    late = J.run(box, 'libs', w, [sys.executable, '/work/p.py'], [case(str(i), ['sleep'], '', 0) for i in range(24)], timeout=.2); eq((any(r['ok'] for r in late), all(r['timeout'] for r in late), 12 <= sum('прервано' not in r['err'] for r in late) <= 16), (False, True, True), 'зависания обрываются')
    pid = box.sh(n, 'sleep 30 > /dev/null & echo $!')['text'].strip(); eq(box.sh(n, f"awk '/^State/{{print $2}}' /proc/{pid}/status 2>/dev/null; true")['text'].strip() in ('', 'Z'), True, 'фоновый процесс не переживает команду')
    base = [True, True, True, True, True, False, True, True]; k = J.kept('p', cs, res, base); eq(('2 examples that passed before your work now fail' in k, 'failing: 4, 6' in k, ' 5: exit' in k), (True, True, False), 'у старой команды показаны только новые поломки')
    eq(J.kept('p', cs, res, [r['ok'] for r in res]), 'p: 5 of 8 examples pass, nothing that passed before your work is broken', 'старая команда цела')
    class Dead(B.Local):
        n = 0
        def cases(self, *a, **q): Dead.n += 1; raise RuntimeError('упал')
    eq([(r['ok'], r['timeout']) for r in J.run(Dead(), 'libs', w, ['x'], cs[:2])], [(False, True)] * 2, 'падение судьи - промах'); eq((Dead.n, len(J.FELL)), (2, 2), 'падение судьи записано, попыток две'); J.FELL.clear()
    class Once(B.Local):
        n = 0
        def cases(self, *a, **q):
            Once.n += 1
            if Once.n == 1: raise RuntimeError('упал')
            return super().cases(*a, **q)
    o = Once(); eq(([r['ok'] for r in J.run(o, 'libs', w, [sys.executable, '/work/p.py'], cs[:4])], len(J.FELL)), ([True] * 4, 1), 'вторая попытка судьи'); J.FELL.clear()
    # --- заглушка-шпаргалка проходит ровно то, что видела
    open(w + '/t.py', 'w').write(stub.table(cs[:4])); eq([r['ok'] for r in J.run(box, 'libs', w, [sys.executable, '/work/t.py'], cs[:4] + [cs[7]], timeout=5)], [True] * 4 + [False], 'шпаргалка')
finally: shutil.rmtree(w)

import pilot as X
eq(X.delta({'a.py': 'x\ny\n\nz\n'}, {'a.py': 'x\nq\nz\nw\n', 'b.py': '1\n', 'c.md': 'не в счёт\n'}), {'добавлено': 3, 'убрано': 1, 'строк было': 3, 'строк стало': 5}, 'счёт строк')
eq(X.verbatim({'a.py': 'def function_one():\n    return first_value\n    return other_value\nx\n'}, {'s': 'def function_one():\n  return first_value\n'}), round(2 / 3, 4), 'дословная доля')
eq(sorted(o[0] for o in X.orders('yaml', 4)), sorted(X.SETS['yaml']), 'первой по разу побывает каждая программа')
d = tempfile.mkdtemp(prefix='onion-test-')
try:
    os.makedirs(d + '/real'); open(d + '/real/a.py', 'w').write('1'); os.symlink('/etc', d + '/real/etc'); os.symlink('/etc/hostname', d + '/real/h.py'); os.symlink(d + '/real', d + '/link'); eq((X.grab(d + '/real'), X.grab(d + '/link')), ({'a.py': '1'}, {}), 'ссылки не открываются')
finally: shutil.rmtree(d)
print('проверок пройдено:', ok)
