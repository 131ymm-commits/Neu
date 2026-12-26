"""Проверки стенда без Docker и без сети: счётчик трат, цикл агента, договор API, судья, правка файлов, счёт строк. Запуск: python3 -I -B test_bench.py"""
import base64, json, os, re, shutil, subprocess, sys, tempfile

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
r, u, log = go('good', [[b('x' * 40000)]] * 400, max_calls=10 ** 6, max_cost=5); eq((r['конец'], r['счетов']), ('предел контекста', 4), 'предел контекста - после четырёх счетов'); eq(max(sum(c[k] for k in P.FIELDS[:3]) for c in r['вызовы']) < 100_000, True, 'за порог цены не вышел')
big = {'bash': lambda i: (log2.append(1) or 'z' * 12_000, False)}; log2 = []; r, u, _ = go('good', [[b('a')]] * 200, tools=big, max_calls=60, max_cost=5); firsts = [m['content'] for m in r['переписка'] if m['role'] == 'user' and isinstance(m['content'], str)]
eq((r['конец'], r['счетов'] >= 2, len(firsts) == r['счетов'], firsts[0], all(x.startswith('задание') and 'start again from this text' in x for x in firsts[1:]), len(log2)), ('предел вызовов инструментов', True, True, 'задание', True, 60), 'полный счёт сменяется новым, вызовы считаются сквозь')
left = [m['content'][-1]['content'] for m in r['переписка'] if m['role'] == 'user' and isinstance(m['content'], list)]; eq([sum(k in x for x in left) for k in ('18 of your 60 tool calls are left', '6 of your 60 tool calls are left')], [1, 1], 'о пределе вызовов сказано по разу на 70 и 90 %'); eq(sum('your context is' in x for x in left) >= 2 * (r['счетов'] - 1), True, 'о полном счёте сказано в каждом счёте')
told = set(); eq([A.near(told, {'a': (p, f'{p}')}) for p in (.5, .69, .7, .8, .9, .95)], ['', '', '\n[limit: 0.7]', '', '\n[limit: 0.9]', ''], 'пороги 70 и 90'); eq(A.near(set(), {'a': (.97, 'x')}), '\n[limit: x]', 'сразу за 90 - одна строка')
class Fails(stub.Client):
    def __init__(self, what): super().__init__('good'); self.what = what
    def plan(self, task): return []
    def create(self, **k):
        self.calls += 1; x = self.what[min(self.calls, len(self.what)) - 1]
        if isinstance(x, Exception): raise x
        return super().create(**k) if x == 'ok' else x
def hit(what):
    c, u, z = Fails(what), P.Purse(9), []; r = A.run(c, u, H, 'п', 'з', {}, sleep=z.append); return c, u, z, r
c, u, z, r = hit([stub.APIConnectionError('x')]); eq((r['конец'], c.calls, len(u.rows)), ('сбой API', 2, 2), 'обрыв связи терпим дважды'); near(u.spent, sum(x['резерв'] for x in u.rows), 'оба обрыва - по худшей цене'); eq(u.quiet > 0 and any(25 < w <= 30 for w in z), True, 'после обрыва ждёт весь стенд')
c, u, z, r = hit(['<html>']); eq((r['конец'], c.calls, {x['вид'] for x in u.rows}), ('сбой API', 2, {'битый ответ'}), 'ответ не в JSON'); near(u.spent, sum(x['резерв'] for x in u.rows), 'битый ответ - по худшей цене'); near(u.held, 0, 'резерв не висит')
c, u, z, r = hit([stub.Obj(content=[], stop_reason=None, usage=stub.Obj(input_tokens=0, output_tokens=0))]); eq((r['конец'], c.calls), ('сбой API', 2), 'ответ без счёта токенов')
c, u, z, r = hit([stub.RateLimitError('x')]); eq((r['конец'], len(u.rows), u.spent), ('сбой API', 8, 0.0), 'занято терпим восемь раз, без платы'); c, u, z, r = hit([stub.RateLimitError('x')] * 5 + ['ok']); eq(r['конец'], 'модель закончила', 'занято, потом ответ')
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
r, u, log = go('cut', [[b('a')]]); eq((r['конец'], log, [c['стоп'] for c in r['вызовы']], [x.get('is_error', False) for x in r['переписка'][3]['content']]), ('модель закончила', ['echo whole', 'a'], ['max_tokens', 'max_tokens', 'tool_use', 'end_turn'], [False, True]), 'обрезанный ответ: целый вызов исполнен, последний - нет')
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
    eq([k in rep for k in ('p: 5 of 8 examples pass', 'failing examples of p: 4, 5, 6\n', 'only in line endings or in the final newline', 'exit code 0, expected 1', 'stopped after the time limit')], [True] * 5, 'отчёт о промахах')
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
    base = [True, True, True, True, True, False, True, True]; k = J.kept('p', cs, res, base); eq((k.split('\n')[:2], ' 5: exit' in k), (['p: 5 of 8 examples pass, and 2 that passed before your work now FAIL', 'failing examples of p: 4, 6'], False), 'у старой команды показаны только новые поломки')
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
    class Weak(B.Local):      # каждый третий случай первого прохода не успевает: машина занята
        n = 0
        def cases(self, image, ws, job, timeout=900):
            Weak.n += 1; r = super().cases(image, ws, job, timeout); return [{**x, 'timeout': True, 'code': None} if Weak.n == 1 and i % 3 == 0 else x for i, x in enumerate(r)]
    r = J.run(Weak(), 'libs', w, [sys.executable, '/work/p.py'], cs[:4]); eq(([x['ok'] for x in r], ['со второго раза' in x for x in r], Weak.n), ([True] * 4, [True, False, False, True], 2), 'случайный сбой не засчитан промахом')
    r = J.run(box, 'libs', w, [sys.executable, '/work/p.py'], cs[4:6]); eq([(x['ok'], 'со второго раза' in x) for x in r], [(False, False)] * 2, 'настоящий промах повторился')
    hang = [case(str(i), ['sleep'], '', 0) for i in range(12)] + [case(str(i), ['эхо'], 'эхо\n', 0) for i in range(12, 40)]; r = J.run(box, 'libs', w, [sys.executable, '/work/p.py'], hang, timeout=1); eq([x['ok'] for x in r], [False] * 12 + [True] * 28, 'двенадцать зависаний не топят остальные случаи')
    r = J.run(Dead(), 'libs', w, ['x'], cs[:2]); eq(['судья упал' in x for x in r], [True] * 2, 'падение судьи помечено'); J.FELL.clear()
    s = J.show(case('7', ['a'], '', 0, {'f': 'нет конца', 'g': 'есть\n', 'h': ''}, stdin='x'), 'p'); eq(s, '$ p a  < STDIN\n--- STDIN\nx\n\\ no newline at end\n--- FILE f\nнет конца\n\\ no newline at end\n--- FILE g\nесть\n\n--- FILE h\n', 'пометка у входов без последнего перевода строки')
    long = J.sheet(['new: 0 of 9 examples pass\n' + 'x' * 30_000, 'a: 40 of 40 examples pass', 'b: 1 of 40 examples pass, and 39 that passed before your work now FAIL\nполомка\n' + 'y' * 30_000]); eq((long.split('\n')[:3], 'поломка' in long, 13_000 < len(long) < 14_200, long.count('[the rest is cut]')), (['new: 0 of 9 examples pass', 'a: 40 of 40 examples pass', 'b: 1 of 40 examples pass, and 39 that passed before your work now FAIL'], True, True, 2), 'длинный отчёт: видны итоги и поломки всех команд')
    eq(J.sheet(['p: 1 of 2 examples pass\nподробно', 'q: 2 of 2 examples pass']), 'p: 1 of 2 examples pass\nq: 2 of 2 examples pass\n\nподробно', 'короткий отчёт целиком')
    # --- заглушка-шпаргалка проходит ровно то, что видела
    open(w + '/t.py', 'w').write(stub.table(cs[:4])); eq([r['ok'] for r in J.run(box, 'libs', w, [sys.executable, '/work/t.py'], cs[:4] + [cs[7]], timeout=5)], [True] * 4 + [False], 'шпаргалка')
finally: shutil.rmtree(w)

import pilot as X
eq(X.delta({'a.py': 'x\ny\n\nz\n'}, {'a.py': 'x\nq\nz\nw\n', 'b.py': '1\n', 'c.md': 'не в счёт\n'}), {'добавлено': 3, 'убрано': 1, 'строк было': 3, 'строк стало': 5}, 'счёт строк')
eq(X.verbatim({'a.py': 'def function_one():\n    return first_value\n    return other_value\nx\n'}, {'s': 'def function_one():\n  return first_value\n'}), round(2 / 3, 4), 'дословная доля')
eq(sorted(o[0] for o in X.orders('yaml', 4)), sorted(X.SETS['yaml']), 'первой по разу побывает каждая программа')
d = tempfile.mkdtemp(prefix='onion-test-')
try:
    a = X.argparse.Namespace(prior=f'{d}/нет,{d}/p', bodies=f'{d}/нет,{d}/p', limit=1, out=d + '/o', sets='', model='haiku'); X.B.Docker = B.Local; w = X.Bench(a, None); w.sha = lambda n: 'хеш ' + n; order = X.SETS['yaml']; sets = {p: 'хеш ' + p for p in order}
    X.pack(d + '/p/runs/join-Y1-body-r1.json.xz', {'конец': 'модель закончила'}); X.pack(d + '/p/runs/join-Y1-body-r2.json.xz', {'конец': 'кошелёк'}); eq([w.done(f'join-Y1-body-r{i}') for i in (1, 2, 3)], [True, False, False], 'готовое не повторяется, оборванное повторяется')
    for k, m, o in ((1, w.model, order), (2, w.model, order), (3, 'другая', order), (4, w.model, order[::-1])): X.pack(f'{d}/p/bodies/yaml-r1-{k}.json.xz', {'модель': m, 'порядок': o, 'тело': {'k': str(k)}, 'закрытые': {'n': k}, 'наборы': sets})
    eq((w.earlier('yaml', 1, order), w.earlier('yaml', 2, order)[0], w.earlier('yaml', 2, order)[2]), ((2, {'k': '2'}, {'n': 2}), 0, {}), 'цепочка продолжается со своего последнего шага'); eq((bool(w.body('yaml', 1, ['тело', 'переходник'])), w.body('yaml', 2, ['тело'])), (True, None), 'готовое тело')
    def refuses(f, *q):
        try: f(*q); return 'прошло'
        except SystemExit as e: return str(e)
    eq('тело построила' in refuses(w.body, 'yaml', 1, ['чужое тело']), True, 'своё тело за чужое не сойдёт'); w.model = 'другая'; eq('тело построила' in refuses(w.body, 'yaml', 1, ['тело']), True, 'чужое тело за своё не сойдёт'); w.model = 'claude-haiku-5-5'
    w.sha = lambda n: 'иной'; eq('на других наборах' in refuses(w.body, 'yaml', 1, ['тело']), True, 'тело, собранное на других наборах, не берётся'); eq(w.earlier('yaml', 1, order)[0], 0, 'цепочка на других наборах не продолжается')
    # одно и то же суждение по живой папке и по копии: ссылка наружу и файл вне папки кода не сдаются
    os.makedirs(d + '/ws/body/common'); os.makedirs(d + '/ws/programs/x'); open(d + '/ws/programs/x/a.py', 'w').write('1\n'); open(d + '/ws/side.py', 'w').write('2\n'); open(d + '/ws/body/m.py', 'w').write('3\n'); os.symlink(d + '/ws/side.py', d + '/ws/body/l.py')
    with X.staged(d + '/ws', 'body', X.grab(d + '/ws/body'), ['programs']) as t: got = sorted(os.path.relpath(os.path.join(r, f), t) for r, _, fs in os.walk(t) for f in fs)
    eq(got, ['body/m.py', 'programs/x/a.py'], 'в копии для судьи - только код и исходники программ')
    with X.staged(d + '/ws', 'body', {}, ['docs']) as t: eq(os.listdir(t), [], 'пустая сдача')
    st = {'род': 'стык', 'открытые': [{'kind': 'а'}, {'kind': 'б'}], 'закрытые': [{'kind': 'а'}] * 9 + [{'kind': 'б'}]}; near(X.alike(st, [True] * 9 + [False]), .5, 'закрытые взвешены по видам открытых'); near(X.alike({**st, 'род': 'программа'}, [True] * 9 + [False]), .9, 'у программ - простая доля')
    # проверка правды перед тратами: верная правда пропускает, испорченная и отсутствующая - нет
    os.makedirs(d + '/s/sets'); a.sets = d + '/s'; open(d + '/ok.py', 'w').write('print(5)\n'); keep = X.J.run; seen = []
    X.J.run = lambda box, image, ws, cmd, cases: (seen.append((image, ws and os.path.basename(ws), cmd)), [{'id': c['id'], 'ok': c['stdout'] == 'верно'} for c in cases])[1]
    for n, o in (('jtbl', 'верно'), ('D1', 'верно'), ('ydiff', 'порча')): X.pack(f'{d}/s/sets/{n}.json.xz', {'открытые': [{'id': '0', 'stdout': 'верно'}], 'закрытые': [{'id': '1', 'stdout': o}]})
    eq((refuses(w.preflight, ['jtbl', 'D1']), sorted(seen, key=str)), ('прошло', sorted([('orig', None, ['jtbl']), ('orig', 'D1', ['python3', '/work/ref1.py'])], key=str)), 'правда повторилась'); eq(("('ydiff', 2, ['1']" in refuses(w.preflight, ['jtbl', 'ydiff']), 'нет наборов' in refuses(w.preflight, ['Y9'])), (True, True), 'правда не повторилась или её нет - платить нельзя'); X.J.run = keep
    os.makedirs(d + '/real'); open(d + '/real/a.py', 'w').write('1'); os.symlink('/etc', d + '/real/etc'); os.symlink('/etc/hostname', d + '/real/h.py'); os.symlink(d + '/real', d + '/link'); eq((X.grab(d + '/real'), X.grab(d + '/link')), ({'a.py': '1'}, {}), 'ссылки не открываются')
finally: shutil.rmtree(d)
# --- строки по местам: новая команда, общая библиотека, старые команды, прочее; в сумме - весь счёт строк
was = {'commands/a.py': '1\n2\n', 'commands/b.py': '1\n', 'common/x.py': 'q\nw\n', 'BODY.md': 'карта\n'}; now = {'commands/a.py': '1\n3\n', 'common/x.py': 'q\nw\ne\n', 'common/y.py': '7\n', 'commands/new.py': 'n\nm\n', 'commands/_help.py': 'h\n', 'BODY.md': 'другая\nкарта\n'}
q = X.places(was, now, 'commands/new.py'); eq(q, {'новая команда': [2, 0], 'common': [2, 0], 'старые команды': [1, 2], 'прочее': [1, 0]}, 'строки по местам'); t = X.delta(was, now); eq([sum(v[i] for v in q.values()) for i in (0, 1)], [t['добавлено'], t['убрано']], 'места складываются в целое')
eq(X.places({}, {'new.py': 'n\n', 'util.py': 'u\n'}, 'new.py'), {'новая команда': [1, 0], 'common': [0, 0], 'старые команды': [0, 0], 'прочее': [1, 0]}, 'строки по местам у переходника')
# --- правила трат между заданиями (план, §8)
import rules as R
d = tempfile.mkdtemp(prefix='onion-test-')
try:
    held = lambda k: [True] * k + [False] * (160 - k)
    def bodies(name, bad, gone=()):
        for g in X.SETS:
            for r in (1, 2, 3):
                if (g, r) not in gone: X.pack(f'{d}/{name}/bodies/{X.LATIN[g]}-r{r}-4.json.xz', {'закрытые': {p: held(bad.get((r, p), bad.get(p, 160))) for p in X.SETS[g]}})
        return {g: tuple(v.values()) for g, v in R.whole(f'{d}/{name}').items()}
    eq(bodies('a', {}), {'yaml': (18, 18, True), 'разные': (18, 18, True)}, 'ворота: целые тела'); eq(bodies('b', {'yamale': 151, 'jtbl': 152}), {'yaml': (9, 18, True), 'разные': (18, 18, True)}, 'ворота: 151 из 160 - не цела, 152 - цела; девяти пар хватает')
    eq(bodies('c', {'yamale': 151, (1, 'shyaml'): 0, 'jtbl': 0, 'ydiff': 0}), {'yaml': (7, 18, False), 'разные': (3, 18, False)}, 'ворота закрыты'); eq(bodies('e', {}, [('yaml', 1), ('yaml', 3)]), {'yaml': (6, 18, False), 'разные': (18, 18, True)}, 'тела, которого нет, целых пар не даёт')
    def joined(name, solved, tasks=12, more=()):
        n = 0; rows = [{'id': 'join-X', 'пропуск': 'нет готового тела'}, {'фаза': 'join', 'задание': 'Y1', 'ветвь': 'тело', 'повтор': 2, 'конец': 'модель закончила', 'решено': True}]
        for t in list(X.PAIRS)[:tasks]:
            for z in ('переходник', 'тело'): rows.append({'фаза': 'join', 'задание': t, 'ветвь': z, 'повтор': 1, 'конец': 'модель закончила', 'решено': n < solved}); n += 1
        for i in more: rows[i + 2]['конец'] = 'кошелёк'
        os.makedirs(f'{d}/{name}'); json.dump(rows, open(f'{d}/{name}/summary.json', 'w')); return R.first(R.rows_of(f'{d}/{name}'))
    say = lambda *q, **k: (lambda x: (x['полных пар'], x['решено'], x['ответ']))(joined(*q, **k))
    eq([say(f'j{i}', i) for i in (2, 3, 21, 22)], [(12, 2, 'почти ничего не решено'), (12, 3, 'трудность годится'), (12, 21, 'трудность годится'), (12, 22, 'почти всё решено')], 'остановка: 2 и 22 из 24')
    eq([say('k8', 8, 8), say('k9', 1, 9), say('k9b', 2, 9), say('k9c', 17, 9)], [(8, 8, 'не определено: достроить первый повтор'), (9, 1, 'почти ничего не решено'), (9, 2, 'трудность годится'), (9, 17, 'почти всё решено')], 'остановка: доля от полных пар')
    eq(say('m', 24, 12, more=(0, 3, 4)), (9, 18, 'почти всё решено'), 'оборванный прогон снимает всю пару'); eq(say('m4', 24, 12, more=(0, 3, 4, 6)), (8, 16, 'не определено: достроить первый повтор'), 'восьми пар мало')
    pay = lambda b, j: ','.join(R.repeats(f'{d}/{b}', f'{d}/{j}')[2]); eq((pay('a', 'j3'), pay('e', 'j3'), pay('c', 'j3'), pay('a', 'j22'), pay('a', 'k8')), (','.join(X.PAIRS), 'D1,D2,D3,D4,D5,D6', '', '', ''), 'кому платить повторы')
    run = lambda b, j: (lambda p: (p.returncode, p.stdout.strip()))(subprocess.run([sys.executable, '-B', R.__file__, 'repeats', f'{d}/{b}', f'{d}/{j}'], capture_output=True, text=True)); eq((run('e', 'j3'), run('c', 'j3'), run('a', 'k8')), ((0, 'D1,D2,D3,D4,D5,D6'), (0, ''), (3, '')), 'правило из командной строки')
    # тело Sonnet: токены цепочек Haiku по ценам Sonnet - руками; шаг, оборванный стендом, не в счёт
    tok = lambda *v: dict(zip(P.FIELDS, v)); near(R.at(S, tok(1000, 2000, 300_000, 4000)), P.cost(S, tok(1000, 2000, 300_000, 4000)), 'пересчёт токенов в цены Sonnet'); near(R.at(H, tok(0, 0, 200_000, 0)), .002, 'без правила о 100 тысячах')
    step = lambda r, out, end='модель закончила': {'фаза': 'build', 'набор': 'yaml', 'повтор': r, 'конец': end, 'токены': tok(0, 0, 0, out)}; os.makedirs(d + '/z1'); json.dump([step(1, 50_000), step(1, 100_000), step(2, 40_000), step(2, 90_000), step(3, 900_000, 'кошелёк'), {**step(1, 990_000), 'набор': 'разные'}], open(d + '/z1/summary.json', 'w'))
    os.makedirs(d + '/z2'); json.dump([{'фаза': 'join', 'набор': 'yaml', 'задание': 'Y1', 'ветвь': z, 'повтор': r, 'конец': 'модель закончила', 'цена': c} for z, r, c in (('тело', 1, .02), ('тело', 2, .04), ('переходник', 1, 9), ('переходник', 2, 9))], open(d + '/z2/summary.json', 'w'))
    q = R.sonnet(d + '/z1', [d + '/z2'], 'yaml', 3.0); near(q['P'], 1.5, 'самая дорогая цепочка: 150 тысяч выхода по 10 долларов'); near(q['H'], round(.03 * 6 * 2 * 1.3, 4), 'стыки Haiku в новом теле'); eq((q['начинать'], q['повторов у чужого тела'], q['предел шага'], q['предел цепочки'], R.sonnet(d + '/z1', [d + '/z2'], 'yaml', 2.72)['начинать']), (True, 2, 2.0, 2.53, True), 'остатка хватает: нужно 2,718'); eq(R.sonnet(d + '/z1', [d + '/z2'], 'yaml', 2.71)['начинать'], False, 'остатка мало')
finally: shutil.rmtree(d)
# --- задания раннера: сумма пределов вызовов равна LIMIT, который видит общий счётчик; общий счётчик складывает всё
import total as Q
JOBS = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/jobs'
for f in ('probe', 'micro', 'build', 'join1', 'join2', 'adapters', 'sonnet2'):
    s = open(f'{JOBS}/{f}.sh', encoding='utf-8').read(); near(float(re.search(r'LIMIT=([\d.]+);', s)[1]), round(sum(map(float, re.findall(r'--limit ([\d.]+)', s))), 6), f'{f}.sh: сумма пределов')
d = tempfile.mkdtemp(prefix='onion-test-')
try:
    for job, rows, said in (('onion01_a/x', [.5, .25], .75), ('onion01_a/y', [1], .2), ('onion01_dry/z', [9], 9), ('onion01_dry2/z', [9], 9), ('onion00_b', [7], 7)):
        os.makedirs(f'{d}/{job}'); json.dump({'потрачено': said, 'строки': [{'цена': x} for x in rows]}, open(f'{d}/{job}/purse.json', 'w'))
    x = Q.spent(d, {'onion01_lost': 2, 'onion01_a': 1}); eq({k: round(v, 9) for k, v in x.items()}, {'onion01_a': 1.75, 'onion01_lost': 2.0}, 'общий счёт: все папки, потерянные - на весь предел, сухие - нет')
    eq([subprocess.run([sys.executable, Q.__file__, str(n), '--root', d], capture_output=True).returncode for n in (10.25, 10.26)], [0, 1], 'общий предел 12 долларов')
finally: shutil.rmtree(d)
print('проверок пройдено:', ok)
