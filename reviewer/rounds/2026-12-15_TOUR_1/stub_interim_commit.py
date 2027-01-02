# -*- coding: utf-8 -*-
"""Заглушка: промежуточный коммит папки раунда регистрации (как 213e807c, f4793355, 21e5b790 у FMM-01 р1 и b2f413fc, 9a49f696
у LADDER-01 р2) с черновиком predictions.json, потом окончательный файл вместе с PREREG. Правки после регистрации нет.
Что скажет замок на итоге? python3 stub_interim_commit.py ПУТЬ_К_reviewer_track.py"""
import importlib.util
import json
import os
import subprocess
import sys
import tempfile

spec = importlib.util.spec_from_file_location('rt', sys.argv[1])
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


def git(d, *a):
    return subprocess.run(['git', '-C', d] + list(a), check=True, capture_output=True, text=True).stdout


with tempfile.TemporaryDirectory() as G:
    for a in (['init', '-q'], ['config', 'user.email', 'x@x'], ['config', 'user.name', 'x'], ['config', 'core.hooksPath', '/dev/null']):
        git(G, *a)
    d = os.path.join('reviewer', 'rounds', '2026-12-16_E-1_3')
    os.makedirs(os.path.join(G, d))
    P = [dict(id='П1', prediction='a', criterion='c', p=0.6)]
    json.dump(P, open(os.path.join(G, d, 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    git(G, 'add', '-A'); git(G, 'commit', '-qm', 'Проверяющий, E-1 р3: файлы раунда на момент коммита (раунд идёт)')
    json.dump(P + [dict(id='П2', prediction='b', criterion='c', p=0.3)], open(os.path.join(G, d, 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    os.makedirs(os.path.join(G, 'experiments', 'E-1'))
    open(os.path.join(G, 'experiments', 'E-1', 'PREREG-E-1.md'), 'w').write('регистрация\n')
    git(G, 'add', '-A'); git(G, 'commit', '-qm', 'E-1: регистрация (PREREG и папка проверяющего, не читая)')
    m.ROOT = G
    rows = [dict(op='round', experiment='E-1', round=3, stage='регистрация', predictions=2, dir=d, findings=[]),
            dict(op='round', experiment='E-1', round=4, stage='итог', findings=[])]
    ok_reg, lines_reg = m.stage_check(rows, 'E-1', 'регистрация')
    ok, lines = m.stage_check(rows, 'E-1', 'итог')
    print('регистрация:', 'закрыт' if ok_reg else 'НЕ закрыт')
    print('итог:', 'закрыт' if ok else 'НЕ закрыт')
    print('\n'.join(lines))
    print('коммитов с файлом:', len(git(G, 'log', '--format=%H', '--', os.path.join(d, 'predictions.json')).split()),
          '; после коммита регистрации файл не менялся:',
          git(G, 'log', '--format=%H', 'HEAD..HEAD', '--', os.path.join(d, 'predictions.json')).strip() == '')
    # правка после регистрации — замок обязан не закрыть итог при любом коде
    json.dump(P + [dict(id='П2', prediction='b', criterion='c', p=0.9)], open(os.path.join(G, d, 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False)
    git(G, 'add', '-A'); git(G, 'commit', '-qm', 'правка предсказаний после регистрации')
    ok2, lines2 = m.stage_check(rows, 'E-1', 'итог')
    print('после правки предсказаний после регистрации — итог:', 'закрыт' if ok2 else 'НЕ закрыт')
    print('\n'.join(lines2))
