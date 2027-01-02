#!/usr/bin/env python3
"""Проверка tools/neighbours.py на игрушечном репозитории: python3 -B tools/test_neighbours.py"""
import contextlib
import importlib.util
import io
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location('neighbours', os.path.join(HERE, 'neighbours.py'))
N = importlib.util.module_from_spec(spec)
spec.loader.exec_module(N)
ok = bad = 0


def check(name, cond):
    global ok, bad
    ok, bad = ok + bool(cond), bad + (not cond)
    if not cond:
        print('  НЕ ПРОШЛО:', name)


def sh(d, *a):
    env = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
    who = ['-c', 'user.name=t', '-c', 'user.email=t@example.org', '-c', 'commit.gpgsign=false', '-c', 'init.defaultBranch=main']
    return subprocess.run(['git', *who, *a], cwd=d, env=env, check=True, capture_output=True, text=True).stdout


def put(d, path, text):
    os.makedirs(os.path.dirname(os.path.join(d, path)) or d, exist_ok=True)
    with open(os.path.join(d, path), 'a', encoding='utf-8') as fh:
        fh.write(text)
    sh(d, 'add', '-A')
    sh(d, 'commit', '-q', '-m', path)


def out(d, *argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        N.main(list(argv), root=d)
    return buf.getvalue()


with tempfile.TemporaryDirectory() as tmp:
    up, me = os.path.join(tmp, 'up'), os.path.join(tmp, 'me')
    os.mkdir(up)
    sh(up, 'init', '-q')
    put(up, 'journal/DECISIONS.md', '# Решения\n\n## 01.01 — общее\n')
    put(up, 'experiments/1_A/REPORT-A.md', 'старый отчёт\n')
    sh(up, 'branch', 'mine')
    sh(up, 'branch', 'merged')
    sh(up, 'checkout', '-q', '-b', 'other')
    put(up, 'journal/DECISIONS.md', '\n## 02.01 — слово автора\n')
    put(up, 'experiments/2_B/REPORT-B.md', 'новый отчёт\n')
    put(up, 'experiments/2_B/data.json', '{}\n')
    put(up, 'reports/Обзор с кириллицей.md', 'обзор\n')
    sh(up, 'checkout', '-q', 'mine')
    sh(tmp, 'clone', '-q', up, me)
    sh(me, 'checkout', '-q', '-B', 'mine', 'origin/mine')
    new = N.news(me)
    check('видна ровно одна ветка: не влитая, не своя без чужих коммитов, не origin/HEAD', [x[0] for x in new] == ['origin/other'])
    check('решение соседней ветки названо, общее — нет', new and new[0][3] == ['02.01 — слово автора'])
    check('новые отчёт и обзор названы, старый отчёт и данные — нет',
          new and new[0][4] == ['experiments/2_B/REPORT-B.md', 'reports/Обзор с кириллицей.md'])
    short, full = out(me), out(me, '--full')
    check('короткая сводка — одна строка со счётом', short.count('\n') == 1 and 'решений 1, отчётов и документов 2' in short)
    check('полная называет решение и файлы', 'решение: 02.01 — слово автора' in full and 'файл: reports/Обзор с кириллицей.md' in full)
    check('просмотр сам ничего не отмечает', not os.path.exists(os.path.join(me, N.SEEN)) and out(me) == short)
    out(me, '--seen')
    check('после отметки нового нет', N.news(me) == [] and 'нового нет' in out(me))
    sh(up, 'checkout', '-q', 'other')
    put(up, 'journal/DECISIONS.md', '\n## 03.01 — ещё слово\n')
    sh(me, 'fetch', '-q', 'origin')
    new = N.news(me)
    check('новый коммит снова виден, и только он', len(new) == 1 and new[0][3:] == (['03.01 — ещё слово'], []))
    sh(me, 'merge', '-q', '--no-edit', 'origin/other')
    check('влитая ветка не показывается', N.news(me) == [])
    sh(up, 'checkout', '-q', 'mine')
    put(up, 'journal/DECISIONS.md', '\n## 04.01 — в моей ветке, но не у меня\n')
    sh(me, 'fetch', '-q', 'origin')
    check('чужой коммит в моей же ветке виден', [x[0] for x in N.news(me)] == ['origin/mine'])
    with open(os.path.join(me, N.SEEN), 'w', encoding='utf-8') as fh:
        fh.write('{сломан')
    check('сломанный файл отметок — всё снова новое, а не падение', N.seen(me) == {})

print(f'проверок {ok + bad}, не прошло {bad}')
sys.exit(1 if bad else 0)
