"""Судья: сравнивает вывод с ожидаемым (stdout байт в байт и код выхода) и пишет отчёт о промахах для модели. Ожидаемые ответы в контейнер не попадают."""
import base64, difflib, json, lzma, os, re, shlex, subprocess

FELL = []       # падения контейнера судьи: печатаются в конце и попадают в целость разбора
PROGS = ('shyaml', 'cfn-flip', 'remarshal', 'yamale', 'csvtomd', 'jtbl', 'ydiff', 'rst-lint')


def load_set(path): return json.loads(lzma.open(path).read())


def bare(c): return {k: c[k] for k in ('id', 'args', 'stdin', 'files')}   # в контейнер - только вход, без ожидаемого ответа


def once(box, image, ws, cmd, cases, pythonpath, procs, timeout):
    """PYTHONHASHSEED=0: приговор повторяется, даже если программа модели печатает множество в случайном порядке."""
    env = {'PYTHONHASHSEED': '0', **({'PYTHONPATH': pythonpath} if pythonpath else {})}
    for last in (False, True):      # контейнер судьи упал (например, программа съела всю память): вторая попытка, потом - промах во всех случаях, с пометкой
        try: res = box.cases(image, ws, {'cmd': cmd, 'env': env, 'procs': procs, 'timeout': timeout, 'cases': [bare(c) for c in cases]}); break
        except (RuntimeError, subprocess.TimeoutExpired) as e:
            FELL.append(f'{cmd}: {str(e)[:300]}')
            if last: res = [{'id': c['id'], 'code': None, 'out': '', 'err': 'the checker was killed: too much memory or time', 'ms': 0, 'timeout': True, 'судья упал': True} for c in cases]
    by = {r['id']: r for r in res}
    return [{**by[c['id']], 'ok': (not by[c['id']]['timeout']) and by[c['id']]['code'] == c['code'] and by[c['id']]['out'] == c['stdout']} for c in cases]


def run(box, image, ws, cmd, cases, pythonpath='', procs=4, timeout=10):
    """Промах судится второй раз и считается, только если повторился: случайная задержка машины - не ошибка программы, а у ветви «тело» сверок вдесятеро больше, чем у «переходника»."""
    if not cases: return []
    out = once(box, image, ws, cmd, cases, pythonpath, procs, timeout); bad = [i for i, r in enumerate(out) if not r['ok'] and 'судья упал' not in r]
    bad.sort(key=lambda i: not out[i]['err'].startswith('прервано'))      # первыми - случаи, до которых из-за чужих зависаний очередь не дошла
    for i, r in zip(bad, once(box, image, ws, cmd, [cases[i] for i in bad], pythonpath, procs, timeout) if bad else []):
        if r['ok']: out[i] = {**r, 'со второго раза': True}
    return out


def visible(s):
    """Управляющие знаки (ESC, NUL, CR) модель видит как \\xNN: иначе их не различить, а NUL и вовсе может не пройти в запрос."""
    return re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', lambda m: f'\\x{ord(m[0]):02x}', s)


def text(b64, n):
    s = visible(base64.b64decode(b64 or '').decode('utf-8', 'backslashreplace'))
    return s if len(s) <= n else s[:n] + f'... [{len(s) - n} more characters]'


def open_end(b64):
    """Пометка «в конце нет перевода строки» - и у входов, и у ответа: без неё модель видит другой вход, чем программа."""
    return '\n\\ no newline at end' if b64 and not base64.b64decode(b64).endswith(b'\n') else ''


def show(c, name):
    """Один случай словами - для файла примеров и для отчёта о промахе."""
    rows = [f'$ {name} ' + ' '.join(shlex.quote(a) for a in c['args']) + ('  < STDIN' if c['stdin'] is not None else '')]
    for head, d in ([('--- STDIN', c['stdin'])] if c['stdin'] is not None else []) + [(f'--- FILE {f}', d) for f, d in c['files'].items()]: rows += [head, text(d, 4000) + open_end(d)]
    return '\n'.join(rows)


def examples(cases, name):
    out = [f'{len(cases)} example runs of `{name}`. A trailing "\\ no newline at end" line means that the text above it does not end with a newline. Control characters are shown as \\xNN, for example \\x1b for the escape character.\nEach example ran in its own directory /tmp/c/ID, which holds the listed files.']
    for c in cases:
        out.append(f'===== EXAMPLE {c["id"]}\n{show(c, name)}\n--- EXPECTED EXIT CODE {c["code"]}\n--- EXPECTED STDOUT\n{text(c["stdout"], 8000)}{open_end(c["stdout"])}')
    return '\n'.join(out) + '\n'


def kept(name, cases, res, base):
    """Отчёт о старой команде: только то, что модель сломала сама. Промахи, которые были до её работы, не показываются как её дело."""
    lost = [(c, r) for c, r, b in zip(cases, res, base) if b and not r['ok']]; now = sum(r['ok'] for r in res)
    if not lost: return f'{name}: {now} of {len(cases)} examples pass, nothing that passed before your work is broken'
    return f'{name}: {now} of {len(cases)} examples pass, and {len(lost)} that passed before your work now FAIL\n' + details(name, lost, 2)


def report(name, cases, res, show_n=3):
    bad = [(c, r) for c, r in zip(cases, res) if not r['ok']]
    return f'{name}: {len(cases) - len(bad)} of {len(cases)} examples pass' + ('\n' + details(name, bad, show_n) if bad else '')


def sheet(parts, limit=14_000):
    """Отчёт для модели: сначала строки-итоги всех команд, потом подробности. Место делится поровну, поэтому длинные промахи новой команды не вытесняют поломки старых."""
    cut = [(p + '\n').split('\n', 1) for p in parts]; out = ['\n'.join(h for h, _ in cut)]; tails = [t.rstrip('\n') for _, t in cut if t.strip()]; room = limit - len(out[0])
    for n, t in enumerate(tails):
        share = room // (len(tails) - n); t = t if len(t) <= share else t[:share] + '\n[the rest is cut]'; room -= len(t); out.append(t)
    return '\n\n'.join(out)


def details(name, bad, show_n):
    rows = [f'failing examples of {name}: ' + ', '.join(c['id'] for c, _ in bad[:40])]
    for c, r in bad[:show_n]:
        rows.append(f'===== {c["id"]}: ' + ('stopped after the time limit' if r['timeout'] else f'exit code {r["code"]}, expected {c["code"]}'))
        rows.append(show(c, name)[:1500])
        if r['out'] != c['stdout']:
            a, b = text(c['stdout'], 6000).splitlines(), text(r['out'], 6000).splitlines()
            d = '\n'.join(difflib.unified_diff(a, b, 'expected stdout', 'your stdout', lineterm='', n=2))
            rows.append((d or 'stdout differs only in line endings or in the final newline')[:2000])
        if r['err']: rows.append('--- your stderr (end)\n' + visible(r['err'][-700:]))
    return '\n'.join(rows)
