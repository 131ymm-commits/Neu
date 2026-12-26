#!/usr/bin/env python3
"""Проверка планов во время слияния (tools/ledger.py verify-plans): план и прогон другой стороны видны, нарушение по-прежнему ловится.
Всё происходит в пустом временном хранилище. Запуск: python3 tools/test_verify_merge.py"""
import os, shutil, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
bad = 0


def world(order):
    """Ветка other добавляет опыт с файлами в порядке order, ветка work сливает её; возвращается код и вывод проверки до коммита слияния."""
    d = tempfile.mkdtemp(); env = dict(os.environ, GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t', GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t'); clock = [1798000000]
    def g(*a): return subprocess.run(['git', '-C', d, *a], env=env, capture_output=True, text=True)
    def commit(m):
        clock[0] += 60; env['GIT_AUTHOR_DATE'] = env['GIT_COMMITTER_DATE'] = f'{clock[0]} +0000'; g('add', '-A'); g('commit', '-qm', m)
    g('init', '-q', '-b', 'work'); os.makedirs(d + '/tools'); shutil.copy(os.path.join(HERE, 'ledger.py'), d + '/tools/ledger.py'); commit('начало')
    g('checkout', '-q', '-b', 'other'); e = d + '/experiments/2026-12-26_X-01'; os.makedirs(e)
    for name in order:
        open(os.path.join(e, name), 'a').write(name + chr(10)); commit(name)
    g('checkout', '-q', 'work'); open(d + '/a.txt', 'w').write('a'); commit('своё'); g('merge', '-q', '--no-commit', '--no-ff', 'other')
    r = subprocess.run([sys.executable, '-B', d + '/tools/ledger.py', 'verify-plans'], env=env, capture_output=True, text=True, cwd=d); shutil.rmtree(d)
    return r.returncode, (r.stdout + r.stderr).strip()


for order, want, what in ((('PREREG-X-01.md', 'REPORT-X-01.md'), 0, 'план раньше прогона'),
                          (('REPORT-X-01.md', 'PREREG-X-01.md'), 1, 'прогон раньше плана'),
                          (('PREREG-X-01.md', 'REPORT-X-01.md', 'PREREG-X-01.md'), 1, 'план изменён после прогона')):
    code, out = world(order); ok = (code != 0) == bool(want) and 'Traceback' not in out; bad += not ok
    print('✓' if ok else '✗', what, '' if ok else out)
print('провалов:', bad); sys.exit(bool(bad))
