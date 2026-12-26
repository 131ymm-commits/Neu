#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Тест нумерации `tools/ledger.py add` (правка 08.12.2026, DECISIONS той же даты).
Правило CLAUDE.md: номера утверждений общие для всех веток; номера, занятые невлитой веткой, пропускаются.
До правки номер был «счёт записей + 1»: в реестре с пропуском он выдавал уже занятый номер (случай 3 — вход, на котором
прежняя формула отвечает неверно; тест это показывает числом).
Запуск: python3 tools/test_ledger_ids.py   (код 1 — есть провал). Работает во временной папке, реестр репозитория не трогает."""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
FAIL = []


def check(name, ok, info=''):
    print(('✓ ' if ok else '✗ ') + name + (f' — {info}' if info and not ok else ''))
    if not ok:
        FAIL.append(name)


def world(ids):
    """Временная копия инструмента с реестром из данных номеров."""
    d = tempfile.mkdtemp(prefix='ledger_ids_')
    os.makedirs(os.path.join(d, 'tools'))
    shutil.copy(os.path.join(HERE, 'ledger.py'), os.path.join(d, 'tools', 'ledger.py'))
    with open(os.path.join(d, 'claims.jsonl'), 'w', encoding='utf-8') as f:
        for i in ids:
            f.write(json.dumps(dict(op='add', id=i, text='утверждение ' + i, status='гипотеза', support='', ts='2026-12-08 00:00'),
                               ensure_ascii=False) + '\n')
    return d


def add(d, *extra):
    r = subprocess.run([sys.executable, os.path.join(d, 'tools', 'ledger.py'), 'add', 'новое утверждение', *extra],
                       capture_output=True, text=True)
    return r.returncode, r.stdout.strip(), r.stderr.strip()


def ids_of(d):
    return [json.loads(l)['id'] for l in open(os.path.join(d, 'claims.jsonl'), encoding='utf-8') if l.strip()]


# 1. пустой реестр
d = world([])
code, out, _ = add(d)
check('пустой реестр: первый номер C-001', code == 0 and out == 'C-001', f'{code} {out}')

# 2. реестр без пропусков: номер тот же, что давал счёт записей
d = world(['C-001', 'C-002', 'C-003'])
code, out, _ = add(d)
check('без пропусков: следующий C-004 (как при счёте записей)', code == 0 and out == 'C-004', f'{code} {out}')

# 3. реестр с пропуском: прежняя формула (счёт записей + 1) дала бы занятый номер
have = ['C-001', 'C-002', 'C-004']
old_formula = 'C-%03d' % (1 + len(have))
d = world(have)
code, out, _ = add(d)
check('вход с известным ответом: прежняя формула на этом реестре даёт занятый номер', old_formula in have, old_formula)
check('с пропуском: новый номер C-005, не занятый', code == 0 and out == 'C-005' and len(set(ids_of(d))) == 4, f'{code} {out}')

# 4. явный номер с пропуском (номера между заняты другой веткой) и следующий за ним
d = world(['C-001', 'C-002', 'C-003'])
code, out, _ = add(d, '--id', 'C-008')
check('--id C-008 при наибольшем C-003: принят', code == 0 and out == 'C-008', f'{code} {out}')
code, out, _ = add(d)
check('после пропуска: следующий без --id — C-009', code == 0 and out == 'C-009', f'{code} {out}')
md = open(os.path.join(d, 'CLAIMS.md'), encoding='utf-8').read()
check('CLAIMS.md собран и содержит оба номера', '| C-008 |' in md and '| C-009 |' in md)

# 5. отказы: занятый номер, номер не больше наибольшего, номер другого вида — реестр не меняется
d = world(['C-001', 'C-002', 'C-004'])
before = ids_of(d)
for bad, why in (('C-002', 'занятый номер'), ('C-003', 'свободный номер не больше наибольшего'), ('C-12', 'две цифры'),
                 ('K-005', 'другая буква'), ('C-005x', 'хвост после номера')):
    code, out, err = add(d, '--id', bad)
    check(f'--id {bad} ({why}): отказ, реестр прежний', code != 0 and ids_of(d) == before, f'{code} {out} {err}')
code, out, _ = add(d, '--id', 'C-005')
check('--id C-005 (наибольший + 1): принят', code == 0 and out == 'C-005', f'{code} {out}')

print(f'\nпровалов: {len(FAIL)}')
sys.exit(1 if FAIL else 0)
