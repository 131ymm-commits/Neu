"""Проверка слияния 02.01.2027: ничего не потеряно. Для каждой из восьми сторон: файл либо тот же побайтно, либо содержит каждую её непустую строку
(номера утверждений — по renumber.json). Строка, которую намеренно снял другой участник (она была до расхождения, а в его файле её нет), потерей не считается. Ещё: номера утверждений, записей ошибок и разделов карты не повторяются.
Запуск: python3 -B docs/2027-01-02_merge/check_merge.py [коммит итога, по умолчанию HEAD]"""
import json, os, re, subprocess, sys
from collections import Counter
from functools import lru_cache

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')); os.chdir(ROOT)
NEW = sys.argv[1] if len(sys.argv) > 1 else 'HEAD'
T = json.load(open('docs/2027-01-02_merge/renumber.json', encoding='utf-8'))['branches']
git = lambda *a: subprocess.run(['git', *a], capture_output=True, check=True).stdout
MINE = '51688486'                          # ветка claude/pensive-franklin-1y9fv5 до слияния
SIDES = {'main': '86d0fd20', 'pensive-franklin-1y9fv5': MINE, 'zealous-carson-87we1s': '13c1ca57', 'practical-pasteur-86vf4h': '0145303d',
         'pensive-albattani-hzfvhj': 'f087f0c4', 'upbeat-dirac-0t7vu0': '4e453c1f', 'nice-mayer-hnhuq8': 'b60988d6', 'nice-heisenberg-gh62kj': '80c1fe4b', 'rattle-translate': '5d752e2d'}
BUILT = {'CLAIMS.md', 'journal/SELF_CALIBRATION.md'}      # собирает инструмент из claims.jsonl и tools/self_calibration.py


def tree(ref):
    out = {}
    for row in git('ls-tree', '-r', '-z', ref).split(b'\0')[:-1]:
        meta, name = row.split(b'\t', 1); out[name.decode('utf-8', 'surrogateescape')] = meta.split()[2].decode()
    return out


@lru_cache(None)
def lines(ref, path):
    try: return git('show', f'{ref}:{path}').decode('utf-8', 'surrogateescape').split('\n')
    except subprocess.CalledProcessError: return []


@lru_cache(None)
def fork(ref): return git('merge-base', MINE, ref).decode().strip() if ref != MINE else SIDES['main']      # моя ветка разошлась с main


def dropped_by(side, path, x):
    """Кто снял строку: она была до расхождения его ветки, а в его файле её нет."""
    return [s for s, ref in SIDES.items() if s != side and s != 'main' and x in lines(fork(ref), path) and x not in lines(ref, path)]


new = tree(NEW); bad = 0; total = 0
for side, ref in SIDES.items():
    old = tree(ref); same = changed = drop = 0; lost_files = [p for p in old if p not in new]
    base = tree(git('merge-base', MINE, ref).decode().strip()) if side not in ('main', 'pensive-franklin-1y9fv5') else {}
    cl = T.get(side, {}).get('claims', {})
    sub = lambda s: re.sub(r'C-\d{3}\b', lambda m: cl.get(m.group(0), m.group(0)), s)
    print(f'== {side}: файлов {len(old)}; нет в итоге: {lost_files[:5]}'); bad += len(lost_files)
    for p, h in old.items():
        if p not in new: continue
        total += 1
        if new[p] == h: same += 1; continue
        if base.get(p) == h: continue                       # эта сторона файл не меняла, его изменила другая
        changed += 1
        if p in BUILT: continue
        have = Counter(lines(NEW, p)); miss = []
        was = Counter(lines(git('merge-base', MINE, ref).decode().strip(), p)) if p in base else Counter()
        for x, n in Counter(lines(ref, p)).items():
            if not x.strip() or was.get(x, 0) >= n: continue        # строка была до расхождения веток
            if have.get(x, 0) < 1 and have.get(sub(x), 0) < 1: miss.append(x)
        who = Counter(w for x in miss for w in dropped_by(side, p, x)[:1]); drop += sum(who.values())
        miss = [x for x in miss if not dropped_by(side, p, x)]
        if miss: bad += 1; print(f'   {p}: строк этой стороны нет в итоге — {len(miss)}'); [print('       ', x[:170]) for x in miss[:8]]
    print(f'   побайтно те же {same}, менялись двумя сторонами {changed}, строк намеренно снято другой стороной {drop}')

ids = Counter(e['id'] for e in map(json.loads, filter(str.strip, lines(NEW, 'claims.jsonl'))) if e['op'] == 'add')
errs = Counter(re.findall(r'^## №\s?(\d+)', '\n'.join(lines(NEW, 'journal/ERRORS.md')), re.M))
secs = Counter(re.findall(r'^## (\d+)\.', '\n'.join(lines(NEW, 'docs/PROJECT_MAP.md')), re.M))
for name, c in (('утверждения', ids), ('записи ошибок', errs), ('разделы карты', secs)):
    twice = {k: v for k, v in c.items() if v > 1}; print(f'{name}: {len(c)}, повторов {twice}'); bad += bool(twice)
print('итог: замечаний', bad)
