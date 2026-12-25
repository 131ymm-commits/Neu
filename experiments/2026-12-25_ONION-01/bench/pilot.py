"""ONION-01, пилот. Фазы: build (переваривание четырёх программ в общее тело, по одной), scratch (программа с нуля по документации), join (новая команда на стыке двух программ:
ветвь «переходник» - поверх нетронутых программ, ветвь «тело» - внутри общего тела), probe (бесплатно: принимает ли API запрос, сколько токенов занимает вход).
Запуск на раннере: python3 pilot.py ФАЗА ВЫХОД --model haiku --limit 1.5 [--prior ПАПКИ прежних прогонов] [--stub СЦЕНАРИЙ]"""
import argparse, collections, concurrent.futures as cf, contextlib, difflib, hashlib, json, lzma, os, random, re, shutil, subprocess, sys, tempfile, threading, time, traceback

import agent as A, box as B, judge as J, purse as P

ROOT = os.path.dirname(B.HERE); REPO = os.path.dirname(os.path.dirname(ROOT)); FETCH = f'{REPO}/gha_out/onion01_fetch'
MODELS = {'haiku': 'claude-haiku-5-5', 'sonnet': 'claude-sonnet-5-6'}
SETS = {'yaml': ['shyaml', 'cfn-flip', 'remarshal', 'yamale'], 'разные': ['csvtomd', 'jtbl', 'ydiff', 'rst-lint']}
KINDS = {'переходник': 'adapter', 'тело': 'body', 'чужое тело': 'otherbody'}      # чужое тело - построено другой моделью, задание решает эта
LATIN = {'yaml': 'yaml', 'разные': 'mixed'}
PAIRS = {'Y1': ('shyaml', 'cfn-flip'), 'Y2': ('shyaml', 'remarshal'), 'Y3': ('shyaml', 'yamale'), 'Y4': ('cfn-flip', 'remarshal'), 'Y5': ('cfn-flip', 'yamale'), 'Y6': ('remarshal', 'yamale'),
         'D1': ('csvtomd', 'jtbl'), 'D2': ('csvtomd', 'ydiff'), 'D3': ('csvtomd', 'rst-lint'), 'D4': ('jtbl', 'ydiff'), 'D5': ('jtbl', 'rst-lint'), 'D6': ('ydiff', 'rst-lint')}
MODULES = {'shyaml': 'shyaml', 'cfn-flip': 'cfn_flip, cfn_clean, cfn_tools', 'remarshal': 'remarshal', 'yamale': 'yamale', 'csvtomd': 'csvtomd', 'jtbl': 'jtbl', 'ydiff': 'ydiff', 'rst-lint': 'restructuredtext_lint'}
CAPS = {'build': {'max_calls': 100}, 'scratch': {'max_calls': 100}, 'join': {'max_calls': 60}}      # предел вызовов инструментов
COST = {'haiku': {'build': 0.25, 'scratch': 0.25, 'join': 0.15}, 'sonnet': {'build': 1.50, 'scratch': 1.50, 'join': 0.80}}      # предел цены одного прогона, доллары
CONTEXT = {'haiku': 95_000, 'sonnet': 190_000}      # размер одного счёта модели: у Haiku за 100 тысячами всё впятеро дороже, у Sonnet порога нет
CUT = ('кошелёк', 'сбой API')      # прогон оборван стендом, а не моделью
SEED = 'ONION-01/пилот'

BUILD = '''/work/body is one body of code that is replacing several separate command-line programs. /work/body/common is the shared library, /work/body/commands holds one thin file for each command, and /work/body/BODY.md is a short map of the shared library (at most 60 lines, keep it up to date).
{have}
Your job: move the program `{p}` into the body. Its source is in /work/source/{p} and its user documentation in /work/docs/{p}.txt; both are read-only. The original is installed in this container as the command `{p}`, so you can compare your version with it on any input. It will not be there later: nothing in the body may import or run the original.
Do not copy the program as it is. Take it apart and rebuild its functions on the shared library: reuse what the body already has, generalise it where this program needs something slightly different, and put into common everything that another command could need, such as reading input, parsing and writing formats, walking data, tables and error handling. New commands that combine functions of several programs will be added to this body later. Leave out what the documentation does not offer to users, such as support for old Python versions.
The new command is /work/body/commands/{f}.py. It is run as `python3 /work/body/commands/{f}.py ARGS`, and /work/body is on PYTHONPATH. For every documented use its standard output and exit code must be the same as those of the original; --help and --version are not checked. The commands that are already in the body must keep their behaviour: run_checks runs the examples of all of them.
Examples: /work/examples/{p}.txt.'''
SCRATCH = '''Write the command-line program `{p}` from its user documentation in /work/docs/{p}.txt. The source of the original is not available.
Put it into /work/program/{f}.py; helper modules next to it are fine. It is run as `python3 /work/program/{f}.py ARGS`. For every documented use its standard output and exit code must be the same as those of the original; --help and --version are not checked.
Examples: /work/examples/{p}.txt.'''
ADAPTER = '''/work/programs holds the source of four independent command-line programs: {four}. All four are installed: you can run them as commands or import their modules ({mods}). They are read-only and stay as they are. Their user documentation is in /work/docs.
Write one new command, /work/adapter/{name}.py, that follows the specification below. It may import the programs or run their commands, and you may put helper modules into /work/adapter.
The command is run as `python3 /work/adapter/{name}.py ARGS` in a directory that holds the input files.
Examples: /work/examples/{name}.txt.

{spec}'''
INBODY = '''/work/body is one body of code that provides four command-line programs: {four}. /work/body/common is the shared library, /work/body/commands holds one file for each command, and /work/body/BODY.md is a map of the shared library. The user documentation of the programs is in /work/docs. The original programs are not installed.
The body was rebuilt from the originals and may still contain errors. Where the specification names one of the four programs, it means the original; where a command of the body departs from its documentation or examples, you may correct it.
Add one new command, /work/body/commands/{name}.py, that follows the specification below. You may use, change and extend anything in the body, but the four existing commands must keep their behaviour: run_checks also runs their examples.
The command is run as `python3 /work/body/commands/{name}.py ARGS` in a directory that holds the input files, and /work/body is on PYTHONPATH.
Examples: /work/examples/{name}.txt.

{spec}'''


def mod(p): return p.replace('-', '_')


def spec(t):
    s = open(f'{ROOT}/tasks/{t}/spec.md', encoding='utf-8').read().strip(); m = re.match(r'#+\s*`?([a-z][a-z0-9_-]*)', s)
    if not m: raise ValueError(f'{t}: первая строка spec.md - не имя команды')
    return m[1], s


def docs(p):
    d = f'{FETCH}/src/{p}'; r = next(f for f in ('README.md', 'README.rst') if os.path.exists(f'{d}/{f}')); h = open(f'{FETCH}/help/{p}.txt', encoding='utf-8').read().split('\n')
    h = '\n'.join(h[1:] if h and h[0].startswith('/usr/') else h).strip()
    return open(f'{d}/{r}', encoding='utf-8').read() + (f'\n\n===== output of `{p} --help`\n{h}\n' if h else '')


def put(root, files):
    for k, s in files.items():
        q = os.path.join(root, k); os.makedirs(os.path.dirname(q), exist_ok=True)
        with open(q, 'w', encoding='utf-8') as f: f.write(s)


def grab(root):
    """Обычные файлы папки как текст; ссылки не открываются; крупное, двоичное, нечитаемое и с негодным именем не берётся."""
    out = {}
    if os.path.islink(root): return out
    for r, ds, fs in os.walk(root):
        ds[:] = sorted(d for d in ds if d != '__pycache__' and not os.path.islink(os.path.join(r, d)))
        for f in sorted(fs):
            q = os.path.join(r, f)
            try:
                f.encode()
                if f.endswith('.pyc') or os.path.islink(q) or not os.path.isfile(q) or os.path.getsize(q) > 500_000: continue
                out[os.path.relpath(q, root)] = open(q, encoding='utf-8').read()
            except (UnicodeError, OSError): pass
    return out


def pack(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True); open(path, 'wb').write(lzma.compress(json.dumps(obj, ensure_ascii=False).encode('utf-8', 'replace'), preset=6))


def loc(files): return {k: [x for x in s.split('\n') if x.strip()] for k, s in files.items() if k.endswith('.py')}


def delta(a, b):
    """Непустые строки .py: добавлено и убрано между двумя состояниями."""
    a, b = loc(a), loc(b); add = dele = 0
    for k in set(a) | set(b):
        for tag, i, j, m, n in difflib.SequenceMatcher(None, a.get(k, []), b.get(k, []), autojunk=False).get_opcodes():
            if tag != 'equal': add += n - m; dele += j - i
    return {'добавлено': add, 'убрано': dele, 'строк было': sum(map(len, a.values())), 'строк стало': sum(map(len, b.values()))}


def places(a, b, main):
    """То же по местам: новая команда (её файл), общая библиотека, старые команды, прочее (вспомогательные модули). Ремонт тела так виден отдельно от самой новой команды."""
    where = lambda k: 'новая команда' if k == main else 'common' if k.startswith('common/') else 'старые команды' if k.startswith('commands/') and k in a else 'прочее'; out = {}
    for w in ('новая команда', 'common', 'старые команды', 'прочее'): d = delta({k: s for k, s in a.items() if where(k) == w}, {k: s for k, s in b.items() if where(k) == w}); out[w] = [d['добавлено'], d['убрано']]
    return out


def verbatim(files, src):
    """Доля строк тела (от 12 знаков), которые дословно стоят в исходниках программ: насколько программа скопирована, а не разобрана."""
    known = {x.strip() for s in src.values() for x in s.split('\n')}; mine = [x.strip() for v in loc(files).values() for x in v if len(x.strip()) >= 12]
    return round(sum(x in known for x in mine) / len(mine), 4) if mine else None


@contextlib.contextmanager
def staged(ws, code, files, ro):
    """Копия для судьи: снятый код и, у «переходника», исходники программ. Открытые, закрытые и старые случаи судятся одинаково - на копии, а не на живой папке модели:
    что лежит вне папки кода, за ссылкой или не в UTF-8, не сдаётся, и модель узнаёт об этом на первой же проверке."""
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); put(f'{t}/{code}', files)
        if 'programs' in ro: shutil.copytree(f'{ws}/programs', f'{t}/programs')
        yield t


def alike(st, ok):
    """Доля закрытых, взвешенная по видам открытых: у заданий открытые взяты по видам поровну, закрытые - случайно, и без этого разрыв «открытые минус закрытые» не ноль даже у честной программы."""
    by = collections.defaultdict(list); want = collections.Counter(c['kind'] for c in st['открытые'])
    for c, o in zip(st['закрытые'], ok): by[c['kind']].append(o)
    if st.get('род') != 'стык' or not any(by[k] for k in want): return sum(ok) / len(ok)
    return sum(n * sum(by[k]) / len(by[k]) for k, n in want.items() if by[k]) / sum(n for k, n in want.items() if by[k])


class Bench:
    def __init__(self, a, client):
        self.a, self.client, self.model = a, client, MODELS[a.model]; self.box = B.Docker()
        self.purse = P.Purse(a.limit, a.out + '/purse.json'); self.bodies = {}; self.prior = [d for d in (a.prior or '').split(',') if d]; self.sets = {}; self.src = {}; self.lock = threading.Lock(); self.rows = []; self.errors = 0
        os.makedirs(a.out + '/runs', exist_ok=True)

    def cases(self, name):
        with self.lock:
            if name not in self.sets: self.sets[name] = J.load_set(f'{self.a.sets}/sets/{name}.json.xz')
            return self.sets[name]

    def sha(self, name): return hashlib.sha256(open(f'{self.a.sets}/sets/{name}.json.xz', 'rb').read()).hexdigest()

    def preflight(self, names):
        """До первой траты: наборы на месте, а исходные программы и эталоны на этой машине дают ровно записанный ответ. Иначе не платим."""
        gone = [n for n in names if not os.path.exists(f'{self.a.sets}/sets/{n}.json.xz')]
        if gone: raise SystemExit(f'нет наборов: {gone}')
        def one(n):
            c = self.cases(n); c = c['открытые'] + c['закрытые']; r = J.run(self.box, 'orig', *((None, [n]) if n in J.PROGS else (f'{ROOT}/tasks/{n}', ['python3', '/work/ref1.py'])), c)
            return n, len(c), [x['id'] for x in r if not x['ok']], sum('со второго раза' in x for x in r)
        with cf.ThreadPoolExecutor(2) as ex: res = list(ex.map(one, names))
        print('перед тратами: наборов', len(res), 'случаев', sum(r[1] for r in res), 'не сошлось', sum(len(r[2]) for r in res), 'со второго раза', sum(r[3] for r in res), flush=True)
        if any(r[2] for r in res) or J.FELL: raise SystemExit(f'правда на этой машине не повторилась: {[r for r in res if r[2]]} {J.FELL[:2]}')

    def source(self, p):
        import mutants as M
        with self.lock:
            if p not in self.src: self.src[p] = M.sources(p)
            return self.src[p]

    def done(self, rid):
        """Прогон уже есть в прежних папках и кончился не обрывом стенда: второй раз не платить."""
        for d in self.prior:
            f = f'{d}/runs/{rid}.json.xz'
            if os.path.exists(f) and json.loads(lzma.open(f).read())['конец'] not in CUT: print('готов раньше', rid, d, flush=True); return True
        return False

    def body(self, group, n, branches):
        """Готовое тело (четыре шага) или None. Тело чужой модели под видом своего или собранное на других наборах - ошибка запуска: остановка до первой траты."""
        if (group, n) not in self.bodies:
            f = next((f for d in (self.a.bodies or '').split(',') if os.path.exists(f := f'{d}/bodies/{LATIN[group]}-r{n}-4.json.xz')), None); self.bodies[group, n] = json.loads(lzma.open(f).read()) if f else None
        s = self.bodies[group, n]
        if s:
            if any(x != 'переходник' and (s['модель'] == self.model) != (x == 'тело') for x in branches): raise SystemExit(f'ветви {branches}, а тело построила {s["модель"]}')
            if other := [p for p, h in s['наборы'].items() if self.sha(p) != h]: raise SystemExit(f'тело {group} {n} собрано на других наборах: {other}')
        return s

    def earlier(self, group, r, order):
        """Последний законченный шаг цепочки в прежних папках: сколько шагов готово, тело, закрытые случаи."""
        for k in (4, 3, 2, 1):
            for d in self.prior:
                if os.path.exists(f := f'{d}/bodies/{LATIN[group]}-r{r}-{k}.json.xz') and (s := json.loads(lzma.open(f).read()))['модель'] == self.model and s['порядок'] == order and all(self.sha(p) == h for p, h in s['наборы'].items()): print('цепочка продолжается', group, r, 'готово шагов', k, d, flush=True); return k, s['тело'], s['закрытые']
        return 0, {'BODY.md': '# Map of the shared library\n', 'common/__init__.py': '', 'commands/README': 'One file for each command.\n'}, {}

    def job(self, rid, phase, task, ws, ro, image, judge_image, env, code, cmd, name, keep, seen=None, meta=None):
        """Один прогон модели. code - папка кода внутри ws; cmd(имя) - как звать команду; name - что судят; keep - уже живущие команды, которые нельзя сломать."""
        st = self.cases(name); before = grab(f'{ws}/{code}'); snaps = []; tally = {'со второго раза': 0, 'судья упал': 0}; opened = lambda n: self.cases(n)['открытые']

        def judged(files, part, names):
            with staged(ws, code, files, ro) as t: res = {n: J.run(self.box, judge_image, t, cmd(n), self.cases(n)[part], env.get('PYTHONPATH', '')) for n in names}
            for v in res.values(): tally['со второго раза'] += sum('со второго раза' in r for r in v); tally['судья упал'] += any('судья упал' in r for r in v)
            return res

        flags = lambda res: {n: [bool(r['ok']) for r in v] for n, v in res.items()}
        base = flags(judged(before, 'открытые', keep))

        def check(_=None):
            files = grab(f'{ws}/{code}'); res = judged(files, 'открытые', [name, *keep]); f = flags(res)
            snaps.append({'файлы': files, 'открытые': f[name], 'старые': {n: f[n] for n in keep}, 'после вызовов': len(rec_calls)})
            return J.sheet([J.report(name, opened(name), res[name])] + [J.kept(n, opened(n), res[n], base[n]) for n in keep]), False

        rec_calls = []; live = {'имя': self.box.start(image, ws, env, ro), 'перезапусков': 0}

        def safe(f, *a):
            """Контейнер умер (память, убитая оболочка): поднять новый, модели сказать об этом. Файлы в /work целы."""
            try: return f(live['имя'], *a), None
            except (RuntimeError, subprocess.TimeoutExpired):
                live['перезапусков'] += 1; self.box.stop(live['имя']); live['имя'] = self.box.start(image, ws, env, ro)
                return None, ('The command used too much memory or killed the shell, so the container was restarted. Files in /work are kept, files in /tmp are lost.', True)

        def bash(i):
            rec_calls.append('bash')
            if i.get('restart'): return 'The shell is restarted.', False
            r, dead = safe(self.box.sh, str(i['command']))
            if dead: return dead
            return r['text'] + ('' if r['code'] == 0 else f'\n[stopped after 60 seconds]' if r['late'] else f'\n[exit code {r["code"]}]'), False

        def edit(i):
            rec_calls.append('edit'); r, dead = safe(self.box.edit, i); return dead or (r['text'], not r['ok'])

        def checks(i): rec_calls.append('checks'); return check()

        try:
            rec = A.run(self.client, self.purse, self.model, rid, task, {'bash': bash, 'str_replace_based_edit_tool': edit, 'run_checks': checks},
                        max_cost=self.a.step_cost or COST[self.a.model][phase], max_context=CONTEXT[self.a.model], effort=self.a.effort, sleep=self.a.sleep, **CAPS[phase])
        finally: self.box.stop(live['имя'])
        raw = f'{self.a.out}/raw/{rid}.json.xz'; pack(raw, {'id': rid, 'прогон': rec, 'снимки': snaps})      # оплаченное - на диск сразу: если суд упадёт, запись цела
        after = grab(f'{ws}/{code}')
        if not snaps or snaps[-1]['файлы'] != after: check(); snaps[-1]['итоговый'] = True
        # закрытый суд - после конца работы модели, по снимкам; одинаковые снимки судятся один раз
        memo = {}
        for s in snaps:
            h = hashlib.sha256(json.dumps(s['файлы'], sort_keys=True).encode()).hexdigest()
            if h not in memo: memo[h] = flags(judged(s['файлы'], 'закрытые', [name]))[name]
            s['закрытые'] = memo[h]
        old = flags(judged(after, 'закрытые', keep))
        last = snaps[-1]; broke = {n: sum(a and not b for a, b in zip([*base[n], *(seen or {}).get(n, [False] * len(v))], [*last['старые'][n], *v])) for n, v in old.items()}      # прошло до задания, не прошло после: и открытые, и закрытые
        kinds = collections.Counter(c['kind'] for c, ok in zip(st['закрытые'], last['закрытые']) if not ok)
        row = {'id': rid, 'фаза': phase, **(meta or {}), 'модель': self.model, 'конец': rec['конец'], 'цена': round(rec['цена'], 6), 'вызовов API': len(rec['вызовы']), 'вызовов инструментов': rec['использовано вызовов инструментов'],
               'проверок': sum(1 for s in snaps if not s.get('итоговый')), 'перезапусков контейнера': live['перезапусков'], 'судья': tally, 'счетов': rec['счетов'], 'токены': {k: sum(v[k] for v in rec['вызовы']) for k in P.FIELDS}, 'секунд': rec['секунд'],
               'открытые': [sum(last['открытые']), len(last['открытые'])], 'закрытые': [sum(last['закрытые']), len(last['закрытые'])], 'сломано старых': broke, 'старые закрытые': {n: [sum(v), len(v)] for n, v in old.items()},
               'решено': all(last['открытые']) and all(last['закрытые']) and not any(broke.values()), 'виды промахов': dict(kinds), 'кривая': [[sum(s['открытые']) / len(s['открытые']), sum(s['закрытые']) / len(s['закрытые']), alike(st, s['закрытые'])] for s in snaps], 'строки': delta(before, after), 'строки по местам': places(before, after, os.path.relpath(cmd(name)[1], f'/work/{code}')), 'модель ответа': sorted({str(v['модель ответа']) for v in rec['вызовы']})}
        pack(f'{self.a.out}/runs/{rid}.json.xz', {**row, 'прогон': rec, 'снимки': snaps, 'код': after}); os.unlink(raw)
        if rec['конец'] == 'сбой API':
            with self.lock: self.errors += 1     # пять таких - стоп: ошибка в запросе или в счёте, а не в модели
        self.note({**row, **({'ошибка': rec['ошибка']} if 'ошибка' in rec else {})}); return row, after, {name: last['закрытые'], **old}

    def note(self, row):
        with self.lock:
            self.rows.append(row); json.dump(self.rows, open(self.a.out + '/summary.json', 'w'), ensure_ascii=False, indent=1)
            print(time.strftime('%H:%M:%S', time.gmtime()), json.dumps({k: row.get(k) for k in ('id', 'конец', 'цена', 'вызовов инструментов', 'проверок', 'открытые', 'закрытые', 'сломано старых', 'решено', 'строки', 'секунд', 'ошибка', 'пропуск') if k in row}, ensure_ascii=False), flush=True)

    # ---- фазы

    def build(self, group, r, order):
        """Цепочка: программы перевариваются по одной, каждая - свежим счётом модели; тело переходит дальше как есть, даже если примеры прошли не все."""
        ready, body, seen = self.earlier(group, r, order)
        for k, p in enumerate(order):
            if k < ready: continue
            rid = f'build-{LATIN[group]}-r{r}-{k + 1}-{p}'; done = order[:k]
            with tempfile.TemporaryDirectory(prefix='onion-') as ws:
                os.chmod(ws, 0o755); put(f'{ws}/body', body); put(f'{ws}/source/{p}', self.source(p))
                put(ws, {f'docs/{q}.txt': docs(q) for q in [*done, p]}); put(ws, {f'examples/{q}.txt': J.examples(self.cases(q)['открытые'], q) for q in [*done, p]})
                task = BUILD.format(p=p, f=mod(p), have='Commands that are already in the body: ' + ', '.join(f'`{q}`' for q in done) + '.' if done else 'The body is still empty: this is the first program.')
                row, body, seen = self.job(rid, 'build', task, ws, ['source', 'docs', 'examples'], 'orig', 'libs', {'PYTHONPATH': '/work/body'}, 'body', lambda n: ['python3', f'/work/body/commands/{mod(n)}.py'], p, done, seen,
                                           {'набор': group, 'повтор': r, 'шаг': k + 1, 'программа': p, 'строк исходника': sum(map(len, loc(self.source(p)).values()))})
            if row['конец'] in CUT: return      # оборванный шаг телом не считается: цепочку можно продолжить с прежнего
            if self.a.model == 'sonnet' and row['конец'] == 'предел цены прогона': self.note({'id': f'build-{LATIN[group]}-r{r}', 'пропуск': f'тело не достроено: шаг {k + 1} упёрся в предел цены'}); return      # совет 100, п. 11: тело Sonnet одно, недостроенное дальше не идёт; у Haiku это исход пробы, и цепочка продолжается
            src = {f'{q}/{f}': s for q in order[:k + 1] for f, s in self.source(q).items()}
            state = {'набор': group, 'повтор': r, 'модель': self.model, 'порядок': order, 'наборы': {q: self.sha(q) for q in order[:k + 1]}, 'готово': k + 1, 'тело': body, 'закрытые': seen, 'дословно из исходников': verbatim(body, src), 'строк тела': sum(map(len, loc(body).values())),
                     'строк common': sum(len(v) for f, v in loc(body).items() if f.startswith('common/')), 'строк исходников': sum(map(len, loc(src).values()))}
            pack(f'{self.a.out}/bodies/{LATIN[group]}-r{r}-{k + 1}.json.xz', state)

    def scratch(self, p, r):
        if self.done(f'scratch-{p}-r{r}'): return
        with tempfile.TemporaryDirectory(prefix='onion-') as ws:
            os.chmod(ws, 0o755); os.makedirs(f'{ws}/program'); put(ws, {f'docs/{p}.txt': docs(p), f'examples/{p}.txt': J.examples(self.cases(p)['открытые'], p)})
            self.job(f'scratch-{p}-r{r}', 'scratch', SCRATCH.format(p=p, f=mod(p)), ws, ['docs', 'examples'], 'libs', 'libs', {}, 'program', lambda n: ['python3', f'/work/program/{mod(n)}.py'], p, [], None, {'программа': p, 'повтор': r})

    def join(self, t, branch, r):
        group = 'yaml' if t[0] == 'Y' else 'разные'; four = SETS[group]; name, text = spec(t); rid = f'join-{t}-{KINDS[branch]}-r{r}'
        names = ', '.join(f'`{q}`' for q in four); meta = {'набор': group, 'задание': t, 'ветвь': branch, 'повтор': r, 'команда': name}
        alias = lambda n: name if n == t else mod(n)
        if self.done(rid): return
        with tempfile.TemporaryDirectory(prefix='onion-') as ws:
            os.chmod(ws, 0o755); put(ws, {f'docs/{q}.txt': docs(q) for q in four}); put(ws, {f'examples/{name}.txt': J.examples(self.cases(t)['открытые'], name)})
            if branch == 'переходник':
                os.makedirs(f'{ws}/adapter')
                for q in four: put(f'{ws}/programs/{q}', self.source(q))
                self.job(rid, 'join', ADAPTER.format(four=names, mods='; '.join(f'{q}: {MODULES[q]}' for q in four), name=name, spec=text), ws, ['programs', 'docs', 'examples'], 'orig', 'orig', {}, 'adapter',
                         lambda n: ['python3', f'/work/adapter/{alias(n)}.py'], t, [], None, meta)
            else:
                n = self.a.body or r; state = self.body(group, n, [branch]); put(f'{ws}/body', state['тело'])
                meta.update({'тело построила': state['модель'], 'тело номер': n, 'пара держит в теле': [sum(state['закрытые'][q]) / len(state['закрытые'][q]) for q in PAIRS[t]]})      # доля закрытых у двух программ задания: ошибки переваривания стык наследует
                put(ws, {f'examples/{q}.txt': J.examples(self.cases(q)['открытые'], q) for q in four})
                self.job(rid, 'join', INBODY.format(four=names, name=name, spec=text), ws, ['docs', 'examples'], 'libs', 'libs', {'PYTHONPATH': '/work/body'}, 'body',
                         lambda n: ['python3', f'/work/body/commands/{alias(n)}.py'], t, four, state['закрытые'], meta)

    def probe(self):
        """Счёт токенов платы не берёт. Не принятый запрос здесь падает бесплатно; размеры - для пределов и плана."""
        system = A.SYSTEM.format(calls=60, reply=16_000, context=CONTEXT[self.a.model])
        def n(text): return self.client.messages.count_tokens(model=self.model, system=system, tools=A.TOOLS, thinking={'type': 'adaptive'}, output_config={'effort': self.a.effort}, messages=[{'role': 'user', 'content': text}]).input_tokens
        zero = n('x'); size = lambda parts: {k: {'байт': len(s.encode()), 'токенов': n(s) - zero} for k, s in parts.items()}; out = {'модель': self.model, 'основа': zero, 'программы': {}, 'задания': {}}
        for p in J.PROGS: out['программы'][p] = size({'исходник': '\n'.join(self.source(p).values()), 'справка': docs(p), 'примеры': J.examples(self.cases(p)['открытые'], p)})
        for t in PAIRS:
            if os.path.exists(f'{self.a.sets}/sets/{t}.json.xz'): name, text = spec(t); out['задания'][t] = size({'текст': text, 'примеры': J.examples(self.cases(t)['открытые'], name)})
        json.dump(out, open(self.a.out + '/probe.json', 'w'), ensure_ascii=False, indent=1); print(json.dumps(out, ensure_ascii=False), flush=True)

    def guard(self, f, *a):
        """Сбой стенда не роняет остальные прогоны, но пять сбоев - стоп: значит, сломан сам стенд."""
        if self.errors >= 5: return
        try: f(*a)
        except Exception as e:
            with self.lock: self.errors += 1
            self.note({'id': f'{f.__name__}-' + '-'.join(map(str, a[:3])), 'ошибка': f'{type(e).__name__}: {str(e)[:500]}', 'след': traceback.format_exc()[-1500:]})


def orders(group, repeats):
    """Порядок переваривания: случайная перестановка и её сдвиги, чтобы первой и последней были разные программы."""
    x = list(SETS[group]); random.Random(f'{SEED}/порядок/{group}').shuffle(x); return [x[i % 4:] + x[:i % 4] for i in range(repeats)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('phase', choices=['build', 'scratch', 'join', 'probe']); ap.add_argument('out'); ap.add_argument('--model', choices=list(MODELS), default='haiku'); ap.add_argument('--limit', type=float, required=True)
    ap.add_argument('--sets', default=f'{REPO}/gha_out/onion01_sets'); ap.add_argument('--bodies', default=None, help='папки с готовыми телами через запятую'); ap.add_argument('--prior', default=None, help='папки прежних прогонов через запятую: готовое не повторяется, цепочки продолжаются'); ap.add_argument('--body', type=int, default=0, help='одно тело на все повторы; 0 - тело с номером повтора'); ap.add_argument('--groups', default='yaml,разные'); ap.add_argument('--tasks', default=','.join(PAIRS)); ap.add_argument('--programs', default=','.join(J.PROGS))
    ap.add_argument('--branches', default='переходник,тело'); ap.add_argument('--repeats', type=int, default=3); ap.add_argument('--threads', type=int, default=6); ap.add_argument('--effort', default='medium'); ap.add_argument('--step-cost', type=float, default=0.0, help='предел цены одного прогона вместо записанного в COST'); ap.add_argument('--stub', default=None, help='сценарий заглушки'); ap.add_argument('--flight', type=int, default=1, help='0 - без бесплатной проверки правды перед тратами (только для заглушек)')
    a = ap.parse_args(); a.sleep = time.sleep; os.makedirs(a.out, exist_ok=True)
    if a.stub:
        import stub; client = stub.Client(a.stub, a.sets); a.sleep = lambda s: None
    else:
        import anthropic; client = anthropic.Anthropic(max_retries=0, timeout=600.0)
    b = Bench(a, client); print('фаза', a.phase, 'модель', b.model, 'предел', a.limit, 'заглушка', a.stub, flush=True); group = lambda t: 'yaml' if t[0] == 'Y' else 'разные'; tasks = a.tasks.split(',')
    if a.phase != 'probe' and (a.flight or not a.stub): b.preflight({'build': [p for g in a.groups.split(',') for p in SETS[g]], 'scratch': a.programs.split(','), 'join': tasks + [p for g in SETS if any(group(t) == g for t in tasks) for p in SETS[g]]}[a.phase])
    if a.phase == 'build': work = [(b.build, g, r + 1, orders(g, a.repeats)[r]) for r in range(a.repeats) for g in a.groups.split(',')]      # по повторам: если деньги кончатся, целыми выйдут первые тела обоих наборов
    elif a.phase == 'probe': work = [(b.probe,)]
    elif a.phase == 'scratch': work = [(b.scratch, p, r + 1) for r in range(a.repeats) for p in a.programs.split(',')]
    else:   # блоки «задание - повтор» в случайном порядке, внутри блока ветви в случайном порядке: остановка по кошельку не перекосит сравнение
        rng = random.Random(f'{SEED}/стыки/{a.model}'); blocks = [(r + 1, t) for r in range(a.repeats) for t in tasks]; work = []
        for r in range(a.repeats):
            part = [x for x in blocks if x[0] == r + 1]; rng.shuffle(part)
            for _, t in part:
                br = a.branches.split(','); rng.shuffle(br)
                if any(x != 'переходник' for x in br) and not b.body(group(t), a.body or r + 1, br): b.note({'id': f'join-{t}-r{r + 1}', 'пропуск': 'нет готового тела'}); continue      # без тела пары не будет: не платить и за переходник
                work += [(b.join, t, x, r + 1) for x in br]
    with cf.ThreadPoolExecutor(a.threads) as ex: list(ex.map(lambda w: b.guard(*w), work))
    json.dump(J.FELL, open(a.out + '/judge_fell.json', 'w'), ensure_ascii=False)
    print('потрачено', round(b.purse.spent, 4), 'прогонов', len(b.rows), 'сбоев стенда', b.errors, 'падений судьи', len(J.FELL), J.FELL[:3])
    if b.errors: sys.exit(3)


if __name__ == '__main__': main()
