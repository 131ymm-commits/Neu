#!/usr/bin/env python3
"""neighbours.py — что нового в соседних ветках: решения автора и отчёты, которых эта ветка не видела.

Зачем: ERRORS № 524 — решения автора и результаты основной линии по три недели лежали в невлитых ветках, и сессия о них не знала.
Ветка «просмотрена», когда её голова записана в journal/neighbours_seen.json. Это значит: её решения и список отчётов я видел,
а не «прочёл всё».

  python3 tools/neighbours.py            одна строка на ветку, где есть новое, или «нового нет»
  python3 tools/neighbours.py --full     новые заголовки journal/DECISIONS.md и новые отчёты каждой ветки
  python3 tools/neighbours.py --seen     отметить головы просмотренными (только после --full)

Сеть не нужна; перед запуском — git fetch origin. Ветки, влитые в текущую, не показываются.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEEN = os.path.join('journal', 'neighbours_seen.json')
REPORT = re.compile(r'^(experiments/[^/]+/(REPORT|README|PILOT)[^/]*\.md|reports/[^/]+\.md|docs/\d{4}-\d\d-\d\d_[^/]+\.md)$')


def git(*a, root=ROOT):
    r = subprocess.run(['git', '--no-optional-locks', '-C', root, '-c', 'core.quotepath=off', *a], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ''


def heads(text):
    return [l[3:].strip() for l in text.splitlines() if l.startswith('## ')]


def seen(root=ROOT):
    try:
        return json.load(open(os.path.join(root, SEEN), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def news(root=ROOT):
    """[(ветка, голова, дата, новые решения, новые отчёты)] — только ветки с новой головой, не влитые в HEAD."""
    here_h = set(heads(git('show', 'HEAD:journal/DECISIONS.md', root=root)))
    here_f = set(git('ls-tree', '-r', '--name-only', 'HEAD', root=root).splitlines())
    done, out = seen(root), []
    refs = git('for-each-ref', '--format=%(refname:short) %(objectname) %(committerdate:short) %(symref)', 'refs/remotes/origin', root=root)
    for line in refs.splitlines():
        part = line.split()
        if len(part) != 3:                                       # символическая ссылка origin/HEAD
            continue
        name, sha, date = part
        if done.get(name) == sha or git('merge-base', sha, 'HEAD', root=root).strip() == sha:
            continue
        old = done.get(name)
        old_h = set(heads(git('show', f'{old}:journal/DECISIONS.md', root=root))) if old else set()
        old_f = set(git('ls-tree', '-r', '--name-only', old, root=root).splitlines()) if old else set()
        h = [x for x in heads(git('show', f'{sha}:journal/DECISIONS.md', root=root)) if x not in here_h and x not in old_h]
        f = [x for x in git('ls-tree', '-r', '--name-only', sha, root=root).splitlines()
             if REPORT.match(x) and x not in here_f and x not in old_f]
        out.append((name, sha, date, h, f))
    return out


def main(argv, root=ROOT):
    new = news(root)
    if '--seen' in argv:
        d = seen(root)
        d.update({n: s for n, s, *_ in new})
        with open(os.path.join(root, SEEN), 'w', encoding='utf-8') as fh:
            json.dump(dict(sorted(d.items())), fh, ensure_ascii=False, indent=1)
            fh.write('\n')
        print(f'  соседние ветки: отмечено просмотренными {len(new)}')
        return
    if not new:
        print('  соседние ветки: нового нет (tools/neighbours.py)')
    for name, _, date, h, f in new:
        print(f'  НОВОЕ В ВЕТКЕ {name.replace("origin/", "")} ({date}): решений {len(h)}, отчётов и документов {len(f)}'
              + (f'; последнее решение: {h[-1][:90]}' if h else '') + ('' if '--full' in argv else ' — python3 tools/neighbours.py --full'))
        if '--full' in argv:
            print('\n'.join('    решение: ' + x for x in h) + ('\n' if h else '') + '\n'.join('    файл: ' + x for x in f))


if __name__ == '__main__':
    main(sys.argv[1:])
