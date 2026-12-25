"""ONION-01, пилот. Фазы: build (переваривание четырёх программ в общее тело, по одной), scratch (программа с нуля по документации), join (новая команда на стыке двух программ:
ветвь «переходник» - поверх нетронутых программ, ветвь «тело» - внутри общего тела). Запуск на раннере: python3 pilot.py ФАЗА ВЫХОД --model haiku --limit 1.5 [--stub]"""
import argparse, collections, concurrent.futures as cf, difflib, hashlib, json, lzma, os, random, re, shutil, subprocess, sys, tempfile, threading, time, traceback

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
INBODY = '''/work/body is one body of code that provides four command-line programs: {four}. /work/body/common is the shared library, /work/body/commands holds one file for each command, and /work/body/BODY.md is a map of the shared library. The user documentation of the programs is in /work/docs. The separate original programs are not installed.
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
    """Обычные файлы папки как текст; ссылки не открываются, крупное и двоичное не берётся."""
    out = {}
    if os.path.islink(root): return out
    for r, ds, fs in os.walk(root):
        ds[:] = sorted(d for d in ds if d != '__pycache__' and not os.path.islink(os.path.join(r, d)))
        for f in sorted(fs):
            q = os.path.join(r, f)
            if f.endswith('.pyc') or os.path.islink(q) or not os.path.isfile(q) or os.path.getsize(q) > 500_000: continue
            try: out[os.path.relpath(q, root)] = open(q, encoding='utf-8').read()
            except UnicodeDecodeError: pass
    return out


def loc(files): return {k: [x for x in s.split('\n') if x.strip()] for k, s in files.items() if k.endswith('.py')}


def delta(a, b):
    """Непустые строки .py: добавлено и убрано между двумя состояниями."""
    a, b = loc(a), loc(b); add = dele = 0
    for k in set(a) | set(b):
        for tag, i, j, m, n in difflib.SequenceMatcher(None, a.get(k, []), b.get(k, []), autojunk=False).get_opcodes():
            if tag != 'equal': add += n - m; dele += j - i
    return {'добавлено': add, 'убрано': dele, 'строк было': sum(map(len, a.values())), 'строк стало': sum(map(len, b.values()))}


def verbatim(files, src):
    """Доля строк тела (от 12 знаков), которые дословно стоят в исходниках программ: насколько программа скопирована, а не разобрана."""
    known = {x.strip() for s in src.values() for x in s.split('\n')}; mine = [x.strip() for v in loc(files).values() for x in v if len(x.strip()) >= 12]
    return round(sum(x in known for x in mine) / len(mine), 4) if mine else None


class Bench:
    def __init__(self, a, client):
        self.a, self.client, self.model = a, client, MODELS[a.model]; self.box = B.Docker()
        self.purse = P.Purse(a.limit, a.out + '/purse.json'); self.sets = {}; self.src = {}; self.lock = threading.Lock(); self.rows = []; self.errors = 0
        os.makedirs(a.out + '/runs', exist_ok=True)

    def cases(self, name):
        with self.lock:
            if name not in self.sets: self.sets[name] = J.load_set(f'{self.a.sets}/sets/{name}.json.xz')
            return self.sets[name]

    def source(self, p):
        import mutants as M
        with self.lock:
            if p not in self.src: self.src[p] = M.sources(p)
            return self.src[p]

    def job(self, rid, phase, task, ws, ro, image, judge_image, env, code, cmd, name, keep, seen=None, meta=None):
        """Один прогон модели. code - папка кода внутри ws; cmd(имя) - как звать команду; name - что судят; keep - уже живущие команды, которые нельзя сломать."""
        st = self.cases(name); before = grab(f'{ws}/{code}'); snaps = []; pp = env.get('PYTHONPATH', ''); opened = lambda n: J.run(self.box, judge_image, ws, cmd(n), self.cases(n)['открытые'], pp)
        base = {n: [bool(r['ok']) for r in opened(n)] for n in keep}

        def check(_=None):
            rows, res = [], {}
            for n in [name, *keep]: c = self.cases(n)['открытые']; res[n] = opened(n); rows.append(J.report(n, c, res[n]) if n == name else J.kept(n, c, res[n], base[n]))
            snaps.append({'файлы': grab(f'{ws}/{code}'), 'открытые': [bool(r['ok']) for r in res[name]], 'старые': {n: sum(r['ok'] for r in res[n]) for n in keep}, 'после вызовов': len(rec_calls)})
            return '\n\n'.join(rows)[:14_000], False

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
                        max_cost=COST[self.a.model][phase], effort=self.a.effort, sleep=self.a.sleep, **CAPS[phase])
        finally: self.box.stop(live['имя'])
        after = grab(f'{ws}/{code}')
        if not snaps or snaps[-1]['файлы'] != after: check(); snaps[-1]['итоговый'] = True
        # закрытый суд - после конца работы модели, по снимкам; одинаковые снимки судятся один раз
        memo = {}
        for s in snaps:
            h = hashlib.sha256(json.dumps(s['файлы'], sort_keys=True).encode()).hexdigest()
            if h not in memo:
                with tempfile.TemporaryDirectory(prefix='onion-') as t:
                    os.chmod(t, 0o755); put(f'{t}/{code}', s['файлы'])
                    for d in ro:
                        if d == 'programs': shutil.copytree(f'{ws}/{d}', f'{t}/{d}')
                    r = J.run(self.box, judge_image, t, cmd(name), st['закрытые'], pp)
                memo[h] = [bool(x['ok']) for x in r]
            s['закрытые'] = memo[h]
        with tempfile.TemporaryDirectory(prefix='onion-') as t:     # старые команды - на том же снятом коде, который пойдёт дальше, а не на живой папке
            os.chmod(t, 0o755); put(f'{t}/{code}', after); old = {n: [bool(r['ok']) for r in J.run(self.box, judge_image, t, cmd(n), self.cases(n)['закрытые'], pp)] for n in keep}
        broke = {n: sum(a and not b for a, b in zip((seen or {}).get(n, [False] * len(v)), v)) for n, v in old.items()}
        last = snaps[-1]; kinds = collections.Counter(c['kind'] for c, ok in zip(st['закрытые'], last['закрытые']) if not ok)
        row = {'id': rid, 'фаза': phase, **(meta or {}), 'модель': self.model, 'конец': rec['конец'], 'цена': round(rec['цена'], 6), 'вызовов API': len(rec['вызовы']), 'вызовов инструментов': rec['использовано вызовов инструментов'],
               'проверок': sum(1 for s in snaps if not s.get('итоговый')), 'перезапусков контейнера': live['перезапусков'], 'токены': {k: sum(v[k] for v in rec['вызовы']) for k in P.FIELDS}, 'секунд': rec['секунд'],
               'открытые': [sum(last['открытые']), len(last['открытые'])], 'закрытые': [sum(last['закрытые']), len(last['закрытые'])], 'сломано старых': broke, 'старые закрытые': {n: [sum(v), len(v)] for n, v in old.items()},
               'решено': all(last['закрытые']) and not any(broke.values()), 'виды промахов': dict(kinds), 'кривая': [[sum(s['открытые']) / len(s['открытые']), sum(s['закрытые']) / len(s['закрытые'])] for s in snaps], 'строки': delta(before, after)}
        full = {**row, 'прогон': rec, 'снимки': [{k: v for k, v in s.items() if k != 'файлы'} for s in snaps], 'код': after}
        open(f'{self.a.out}/runs/{rid}.json.xz', 'wb').write(lzma.compress(json.dumps(full, ensure_ascii=False).encode(), preset=6))
        if rec['конец'] == 'сбой API':
            with self.lock: self.errors += 1     # пять таких - стоп: ошибка в запросе или в счёте, а не в модели
        self.note({**row, **({'ошибка': rec['ошибка']} if 'ошибка' in rec else {})}); return row, after, {name: last['закрытые'], **old}

    def note(self, row):
        with self.lock:
            self.rows.append(row); json.dump(self.rows, open(self.a.out + '/summary.json', 'w'), ensure_ascii=False, indent=1)
            print(time.strftime('%H:%M:%S', time.gmtime()), json.dumps({k: row.get(k) for k in ('id', 'конец', 'цена', 'вызовов инструментов', 'проверок', 'открытые', 'закрытые', 'сломано старых', 'решено', 'строки', 'секунд', 'ошибка')}, ensure_ascii=False), flush=True)

    # ---- фазы

    def build(self, group, r, order):
        """Цепочка: программы перевариваются по одной, каждая - свежим счётом модели; тело переходит дальше как есть, даже если примеры прошли не все."""
        body = {'BODY.md': '# Map of the shared library\n', 'common/__init__.py': '', 'commands/README': 'One file for each command.\n'}; seen = {}
        for k, p in enumerate(order):
            rid = f'build-{LATIN[group]}-r{r}-{k + 1}-{p}'; done = order[:k]
            with tempfile.TemporaryDirectory(prefix='onion-') as ws:
                os.chmod(ws, 0o755); put(f'{ws}/body', body); put(f'{ws}/source/{p}', self.source(p))
                put(ws, {f'docs/{q}.txt': docs(q) for q in [*done, p]}); put(ws, {f'examples/{q}.txt': J.examples(self.cases(q)['открытые'], q) for q in [*done, p]})
                task = BUILD.format(p=p, f=mod(p), have='Commands that are already in the body: ' + ', '.join(f'`{q}`' for q in done) + '.' if done else 'The body is still empty: this is the first program.')
                row, body, seen = self.job(rid, 'build', task, ws, ['source', 'docs', 'examples'], 'orig', 'libs', {'PYTHONPATH': '/work/body'}, 'body', lambda n: ['python3', f'/work/body/commands/{mod(n)}.py'], p, done, seen,
                                           {'набор': group, 'повтор': r, 'шаг': k + 1, 'программа': p, 'строк исходника': sum(map(len, loc(self.source(p)).values()))})
            src = {f'{q}/{f}': s for q in order[:k + 1] for f, s in self.source(q).items()}
            state = {'набор': group, 'повтор': r, 'модель': self.model, 'порядок': order, 'готово': k + 1, 'тело': body, 'закрытые': seen, 'дословно из исходников': verbatim(body, src), 'строк тела': sum(map(len, loc(body).values())),
                     'строк common': sum(len(v) for f, v in loc(body).items() if f.startswith('common/')), 'строк исходников': sum(map(len, loc(src).values()))}
            os.makedirs(self.a.out + '/bodies', exist_ok=True); open(f'{self.a.out}/bodies/{LATIN[group]}-r{r}-{k + 1}.json.xz', 'wb').write(lzma.compress(json.dumps(state, ensure_ascii=False).encode()))
            if row['конец'] in ('кошелёк', 'сбой API'): return

    def scratch(self, p, r):
        with tempfile.TemporaryDirectory(prefix='onion-') as ws:
            os.chmod(ws, 0o755); os.makedirs(f'{ws}/program'); put(ws, {f'docs/{p}.txt': docs(p), f'examples/{p}.txt': J.examples(self.cases(p)['открытые'], p)})
            self.job(f'scratch-{p}-r{r}', 'scratch', SCRATCH.format(p=p, f=mod(p)), ws, ['docs', 'examples'], 'libs', 'libs', {}, 'program', lambda n: ['python3', f'/work/program/{mod(n)}.py'], p, [], None, {'программа': p, 'повтор': r})

    def join(self, t, branch, r):
        group = 'yaml' if t[0] == 'Y' else 'разные'; four = SETS[group]; name, text = spec(t); rid = f'join-{t}-{KINDS[branch]}-r{r}'
        names = ', '.join(f'`{q}`' for q in four); meta = {'набор': group, 'задание': t, 'ветвь': branch, 'повтор': r, 'команда': name}
        alias = lambda n: name if n == t else mod(n)
        with tempfile.TemporaryDirectory(prefix='onion-') as ws:
            os.chmod(ws, 0o755); put(ws, {f'docs/{q}.txt': docs(q) for q in four}); put(ws, {f'examples/{name}.txt': J.examples(self.cases(t)['открытые'], name)})
            if branch == 'переходник':
                os.makedirs(f'{ws}/adapter')
                for q in four: put(f'{ws}/programs/{q}', self.source(q))
                self.job(rid, 'join', ADAPTER.format(four=names, mods='; '.join(f'{q}: {MODULES[q]}' for q in four), name=name, spec=text), ws, ['programs', 'docs', 'examples'], 'orig', 'orig', {}, 'adapter',
                         lambda n: ['python3', f'/work/adapter/{alias(n)}.py'], t, [], None, meta)
            else:
                n = self.a.body or r; f = f'{self.a.bodies}/bodies/{LATIN[group]}-r{n}-4.json.xz'
                if not os.path.exists(f): print('пропуск', rid, 'готового тела нет:', f, flush=True); return      # цепочку оборвал кошелёк: это не сбой стенда, пара просто не сложится
                state = json.loads(lzma.open(f).read()); put(f'{ws}/body', state['тело']); meta.update({'тело построила': state['модель'], 'тело номер': n})
                if (state['модель'] == self.model) != (branch == 'тело'): raise ValueError(f'ветвь «{branch}», а тело построила {state["модель"]}')
                put(ws, {f'examples/{q}.txt': J.examples(self.cases(q)['открытые'], q) for q in four})
                self.job(rid, 'join', INBODY.format(four=names, name=name, spec=text), ws, ['docs', 'examples'], 'libs', 'libs', {'PYTHONPATH': '/work/body'}, 'body',
                         lambda n: ['python3', f'/work/body/commands/{alias(n)}.py'], t, four, state['закрытые'], meta)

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
    ap = argparse.ArgumentParser(); ap.add_argument('phase', choices=['build', 'scratch', 'join']); ap.add_argument('out'); ap.add_argument('--model', choices=list(MODELS), default='haiku'); ap.add_argument('--limit', type=float, required=True)
    ap.add_argument('--sets', default=f'{REPO}/gha_out/onion01_sets'); ap.add_argument('--bodies', default=None); ap.add_argument('--body', type=int, default=0, help='одно тело на все повторы; 0 - тело с номером повтора'); ap.add_argument('--groups', default='yaml,разные'); ap.add_argument('--tasks', default=','.join(PAIRS)); ap.add_argument('--programs', default=','.join(J.PROGS))
    ap.add_argument('--branches', default='переходник,тело'); ap.add_argument('--repeats', type=int, default=3); ap.add_argument('--threads', type=int, default=6); ap.add_argument('--effort', default='medium'); ap.add_argument('--stub', default=None, help='сценарий заглушки')
    a = ap.parse_args(); a.sleep = time.sleep; os.makedirs(a.out, exist_ok=True)
    if a.stub:
        import stub; client = stub.Client(a.stub, a.sets); a.sleep = lambda s: None
    else:
        import anthropic; client = anthropic.Anthropic(max_retries=0, timeout=600.0)
    b = Bench(a, client); print('фаза', a.phase, 'модель', b.model, 'предел', a.limit, 'заглушка', a.stub, flush=True)
    if a.phase == 'build': work = [(b.build, g, r + 1, o) for g in a.groups.split(',') for r, o in enumerate(orders(g, a.repeats))]
    elif a.phase == 'scratch': work = [(b.scratch, p, r + 1) for r in range(a.repeats) for p in a.programs.split(',')]
    else:   # блоки «задание - повтор» в случайном порядке, внутри блока ветви в случайном порядке: остановка по кошельку не перекосит сравнение
        rng = random.Random(f'{SEED}/стыки/{a.model}'); blocks = [(r + 1, t) for r in range(a.repeats) for t in a.tasks.split(',')]; work = []
        for r in range(a.repeats):
            part = [x for x in blocks if x[0] == r + 1]; rng.shuffle(part)
            for _, t in part:
                br = a.branches.split(','); rng.shuffle(br); work += [(b.join, t, x, r + 1) for x in br]
    with cf.ThreadPoolExecutor(a.threads) as ex: list(ex.map(lambda w: b.guard(*w), work))
    json.dump(J.FELL, open(a.out + '/judge_fell.json', 'w'), ensure_ascii=False)
    print('потрачено', round(b.purse.spent, 4), 'прогонов', len(b.rows), 'сбоев стенда', b.errors, 'падений судьи', len(J.FELL), J.FELL[:3])
    if b.errors: sys.exit(3)


if __name__ == '__main__': main()
