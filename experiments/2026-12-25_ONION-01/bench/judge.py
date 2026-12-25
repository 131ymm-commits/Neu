"""Судья: сравнивает вывод с ожидаемым (stdout байт в байт и код выхода) и пишет отчёт о промахах для модели. Ожидаемые ответы в контейнер не попадают."""
import base64, difflib, json, lzma, os, re, shlex, subprocess

FELL = []       # падения контейнера судьи: печатаются в конце и попадают в целость разбора
PROGS = ('shyaml', 'cfn-flip', 'remarshal', 'yamale', 'csvtomd', 'jtbl', 'ydiff', 'rst-lint')


def load_set(path): return json.loads(lzma.open(path).read())


def bare(c): return {k: c[k] for k in ('id', 'args', 'stdin', 'files')}   # в контейнер - только вход, без ожидаемого ответа


def run(box, image, ws, cmd, cases, pythonpath='', procs=4, timeout=10):
    """PYTHONHASHSEED=0: приговор повторяется, даже если программа модели печатает множество в случайном порядке."""
    if not cases: return []
    env = {'PYTHONHASHSEED': '0', **({'PYTHONPATH': pythonpath} if pythonpath else {})}
    for last in (False, True):      # контейнер судьи упал (например, программа съела всю память): вторая попытка, потом - промах во всех случаях, с пометкой
        try: res = box.cases(image, ws, {'cmd': cmd, 'env': env, 'procs': procs, 'timeout': timeout, 'cases': [bare(c) for c in cases]}); break
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            FELL.append(f'{cmd}: {str(e)[:300]}')
            if last: res = [{'id': c['id'], 'code': None, 'out': '', 'err': 'the checker was killed: too much memory or time', 'ms': 0, 'timeout': True} for c in cases]
    by = {r['id']: r for r in res}
    return [{**by[c['id']], 'ok': (not by[c['id']]['timeout']) and by[c['id']]['code'] == c['code'] and by[c['id']]['out'] == c['stdout']} for c in cases]


def visible(s):
    """Управляющие знаки (ESC, NUL, CR) модель видит как \\xNN: иначе их не различить, а NUL и вовсе может не пройти в запрос."""
    return re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', lambda m: f'\\x{ord(m[0]):02x}', s)


def text(b64, n):
    s = visible(base64.b64decode(b64 or '').decode('utf-8', 'backslashreplace'))
    return s if len(s) <= n else s[:n] + f'... [{len(s) - n} more characters]'


def show(c, name):
    """Один случай словами - для файла примеров и для отчёта о промахе."""
    rows = [f'$ {name} ' + ' '.join(shlex.quote(a) for a in c['args']) + ('  < STDIN' if c['stdin'] is not None else '')]
    if c['stdin'] is not None: rows += ['--- STDIN', text(c['stdin'], 4000)]
    for f, d in c['files'].items(): rows += [f'--- FILE {f}', text(d, 4000)]
    return '\n'.join(rows)


def examples(cases, name):
    out = [f'{len(cases)} example runs of `{name}`. A trailing "\\ no newline at end" line means that the text above it does not end with a newline. Control characters are shown as \\xNN, for example \\x1b for the escape character.\nEach example ran in its own directory /tmp/c/ID, which holds the listed files.']
    for c in cases:
        exp = text(c['stdout'], 8000)
        out.append(f'===== EXAMPLE {c["id"]}\n{show(c, name)}\n--- EXPECTED EXIT CODE {c["code"]}\n--- EXPECTED STDOUT\n{exp}' + ('' if exp.endswith('\n') or not exp else '\n\\ no newline at end'))
    return '\n'.join(out) + '\n'


def kept(name, cases, res, base):
    """Отчёт о старой команде: только то, что модель сломала сама. Промахи, которые были до её работы, не показываются как её дело."""
    lost = [(c, r) for c, r, b in zip(cases, res, base) if b and not r['ok']]; now = sum(r['ok'] for r in res)
    if not lost: return f'{name}: {now} of {len(cases)} examples pass, nothing that passed before your work is broken'
    return f'{name}: {len(lost)} examples that passed before your work now fail\n' + report(name, [c for c, _ in lost], [r for _, r in lost], 2)


def report(name, cases, res, show_n=3):
    bad = [(c, r) for c, r in zip(cases, res) if not r['ok']]
    rows = [f'{name}: {len(cases) - len(bad)} of {len(cases)} examples pass']
    if bad: rows.append('failing: ' + ', '.join(c['id'] for c, _ in bad[:40]))
    for c, r in bad[:show_n]:
        rows.append(f'===== {c["id"]}: ' + ('stopped after the time limit' if r['timeout'] else f'exit code {r["code"]}, expected {c["code"]}'))
        rows.append(show(c, name)[:1500])
        if r['out'] != c['stdout']:
            a, b = text(c['stdout'], 6000).splitlines(), text(r['out'], 6000).splitlines()
            d = '\n'.join(difflib.unified_diff(a, b, 'expected stdout', 'your stdout', lineterm='', n=2))
            rows.append((d or 'stdout differs only in line endings or in the final newline')[:2000])
        if r['err']: rows.append('--- your stderr (end)\n' + visible(r['err'][-700:]))
    return '\n'.join(rows)
