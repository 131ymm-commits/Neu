#!/usr/bin/env python3
"""csvtdiff [-u] [-w N] [-p N] [-d DELIM] [-k COLUMN] OLD.csv NEW.csv

Разница двух CSV: оба файла — таблицы одной формы, дифф раскрашивает ydiff.
"""
import argparse
import csv
import difflib
import re
import subprocess
import sys

import csvtomd


def fail(message):
    """Код 2, в стандартный вывод — ничего."""
    print(f'csvtdiff: {message}', file=sys.stderr)
    sys.exit(2)


def read_table(path, delimiter):
    """Строки файла так, как их читает csvtomd; короткие дополнены."""
    try:
        # csvtomd открывает файл в режиме 'rU', которого нет с Python 3.11;
        # обычный текстовый режим переводит концы строк так же.
        with open(path) as file:
            table = csvtomd.csv_to_table(file, delimiter)
    except (OSError, UnicodeError, csv.Error) as error:
        fail(f'{path}: {error}')
    if not table:
        fail(f'{path} is empty')
    return csvtomd.normalize_cols(table)


def arrange(table, columns, key):
    """Правила 1 и 2: столбцы `columns` (нет в файле — пусто) и сортировка."""
    header, *rows = table
    if key is not None:
        at = header.index(key)
        rows.sort(key=lambda row: row[at])  # равные не меняются местами
    places = [header.index(name) if name in header else None
              for name in columns]
    return [['' if at is None else row[at] for at in places]
            for row in [header, *rows]]


def lay_out(old, new, padding):
    """Правило 3: строки обеих таблиц, ширина столбцов у них общая."""
    padded = csvtomd.pad_cells(old + new)
    return [csvtomd.md_table(table, padding=padding).split('\n')
            for table in (padded[:len(old)], padded[len(old):])]


def make_diff(old_lines, new_lines, old_name, new_name):
    """Правила 4 и 5: дифф, вдали от начала — с шапкой новой таблицы."""
    diff = list(difflib.unified_diff(
        [line + '\n' for line in old_lines],
        [line + '\n' for line in new_lines],
        fromfile=old_name, tofile=new_name, n=3))
    for i, line in enumerate(diff):
        # Строки таблиц начинаются с ' ', '-' или '+', так что это всегда кусок.
        start = re.match(r'@@ -(\d+)', line)
        if start and start[1] != '1':
            diff[i] = f'{line[:-1]} {new_lines[0]}\n'
    return ''.join(diff)


def main():
    parser = argparse.ArgumentParser(prog='csvtdiff')
    parser.add_argument('-u', '--unified', action='store_true')
    parser.add_argument('-w', '--width', type=int, metavar='N')
    parser.add_argument('-p', '--padding', type=csvtomd.check_negative,
                        default=csvtomd.DEFAULT_PADDING)
    parser.add_argument('-d', '--delimiter', default=',')
    parser.add_argument('-k', dest='key', metavar='COLUMN')
    parser.add_argument('old', metavar='OLD.csv')
    parser.add_argument('new', metavar='NEW.csv')
    args = parser.parse_args()

    old = read_table(args.old, args.delimiter)
    new = read_table(args.new, args.delimiter)
    if args.key is not None and not (args.key in old[0] and args.key in new[0]):
        fail(f'no column {args.key!r} in both files')

    columns = new[0] + [name for name in old[0] if name not in new[0]]
    old_lines, new_lines = lay_out(arrange(old, columns, args.key),
                                   arrange(new, columns, args.key),
                                   args.padding)
    diff = make_diff(old_lines, new_lines, args.old, args.new)
    if not diff:
        return 0

    width = args.width
    if width is None:
        width = max(map(len, old_lines + new_lines))
    command = ['ydiff', '-c', 'always', '-p', 'cat', '-w', str(width)]
    if args.unified:
        command.append('-u')
    subprocess.run(command, input=diff.encode('utf-8', 'surrogateescape'),
                   check=True)
    return 1


if __name__ == '__main__':
    sys.exit(main())
