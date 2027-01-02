"""Раунд MAIN 2. Кто вёл Factorio в октябре: подпись сессии (Claude-Session) у коммитов 1–12 октября.
Линии — по правилам счёта автора (count_work.py, как библиотека). Файлов не пишет. Запуск из корня репозитория: python3 -B <этот файл>"""
import collections, re, runpy, subprocess, sys
sys.argv = ['x']
m = runpy.run_path('docs/2027-01-02_course/count_work.py', run_name='lib')
out = subprocess.run(['git', '--no-optional-locks', '-c', 'core.quotepath=off', 'log', '--all', '--no-merges', '--since=2026-09-29', '--until=2026-10-15',
                      '--format=@%H%x09%ad%x09%(trailers:key=Claude-Session,valueonly,separator=%x2C)%x09%s', '--date=short', '--name-only'],
                     capture_output=True, text=True, check=True).stdout
cur, C = None, []
for l in out.split('\n'):
    if l.startswith('@'):
        h, d, s, t = l[1:].split('\t', 3)
        cur = dict(h=h, d=d, s=s.rsplit('_', 1)[-1][:10] or '—', t=t, f=[]); C.append(cur)
    elif l and cur: cur['f'].append(l)
NAME = {'01EAUcgUVu': 'этот исследовательский чат (в нём же SELECT-01)', '01ETdhDVrR': 'чат Factorio', '0166CMgFMV': 'чат Dota 2'}
def ids(c): return {k.group(1) for f in c['f'] for k in [re.match(r'experiments/[\d-]+_([^/]+)/', f)] if k}
what, lines = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
for c in C:
    if m['MACHINE'].search(c['t']) or not '2026-10-01' <= c['d'] <= '2026-10-12': continue
    i = ids(c)
    k = ('Factorio: ROCKET-01, ROCKET-02, FACTORIO-01' if any(re.match('ROCKET|FACTORIO', x) for x in i) else
         'Factorio: PLAY-01' if any(x.startswith('PLAY') for x in i) else
         'Factorio: мод Magnetics' if any(f.startswith('games/Factorio') for f in c['f']) else
         'SELECT-01 (основа)' if any(x.startswith('SELECT') for x in i) else None)
    if k: what[k][c['s']] += 1
    ls, _ = m['lines_of'](c['f'])
    if ls != {m['REST']}:
        for x in ls: lines[c['s']][x] += 1 / len(ls)
print('Коммиты 1–12 октября: чей чат')
for k, v in what.items(): print('  %-46s' % k, {NAME.get(a, a): n for a, n in v.items()})
print('Доли по чатам (правила счёта автора, коммиты с линией)')
for s, w in sorted(lines.items(), key=lambda x: -sum(x[1].values())):
    al = sum(w.values()); base = w[m['MAIN']] + sum(w[x] for x in m['HEADS'])
    print('  %-50s с линией %5.1f; в сторону %3.0f %%;' % (NAME.get(s, s), al, 100 * (al - base) / al), {a: round(n, 1) for a, n in w.items()})
