#!/usr/bin/env python3
"""Сверка строк о папках без отчёта: цитата стоит в названном файле дословно, поля заполнены, папки все.

Запуск из корня репозитория: python3 -I docs/2027-01-02_course/check_folders.py ФАЙЛ.json
Код 0 — всё сошлось, 1 — есть расхождения.
"""
import json
import os
import re
import sys

STATES = {'итог записан в другом месте', 'остановлен на пилоте', 'остановлен до прогона', 'итог в другой ветке',
          'прерван', 'вспомогательная папка'}
WHAT = {'закрыть', 'дописать', 'влить'}


def folders():
    """Папки опытов без файла отчёта — та же мера, что у tools/ledger.py brief."""
    out = []
    for d in sorted(os.listdir('experiments')):
        p = os.path.join('experiments', d)
        if os.path.isdir(p) and not any(re.search(r'REPORT', f) for f in os.listdir(p)):
            out.append(d)
    return out


def squeeze(s):
    return re.sub(r'\s+', ' ', s).strip()


def main():
    rows = json.load(open(sys.argv[1], encoding='utf-8'))['rows']
    bad = []
    seen = [r.get('folder') for r in rows]
    for f in seen:
        if seen.count(f) > 1:
            bad.append(f'{f}: строка повторена')
    for r in rows:
        n = r.get('folder', '?')
        for k in ('asked', 'found', 'state', 'what', 'why'):
            if not str(r.get(k, '')).strip():
                bad.append(f'{n}: пустое поле {k}')
        if r.get('state') not in STATES:
            bad.append(f'{n}: состояние не из списка — {r.get("state")}')
        if r.get('what') not in WHAT:
            bad.append(f'{n}: решение не из списка — {r.get("what")}')
        q = r.get('quote') or {}
        f, t = q.get('file', ''), squeeze(q.get('text', ''))
        if len(t) < 25:
            bad.append(f'{n}: цитата короче 25 знаков')
        elif not os.path.isfile(f):
            bad.append(f'{n}: нет файла {f}')
        elif t not in squeeze(open(f, encoding='utf-8', errors='replace').read()):
            bad.append(f'{n}: цитаты нет в {f}')
    for f in folders():
        if f not in seen:
            bad.append(f'{f}: строки нет')
    for b in bad:
        print('  ', b)
    print(f'строк {len(rows)}, папок без отчёта {len(folders())}, расхождений {len(bad)}')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
