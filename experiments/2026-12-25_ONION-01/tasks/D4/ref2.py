#!/usr/bin/env python3
"""prfiles [--max N] [--cols=N] [-t] [-u] [-w N] < FILES.json

Файлы запроса на слияние из GitHub API: обзорная таблица (jtbl) и диффы (ydiff).
"""
import argparse
import io
import shutil
import subprocess
import sys

import jtbl.cli
import ydiff


def read_records():
    """Записи со стандартного ввода так, как их читает jtbl."""
    read, records = jtbl.cli.get_json(jtbl.cli.get_stdin(), columns=80)
    if not read:
        sys.exit(records)
    for record in records:
        if not isinstance(record, dict):
            sys.exit('prfiles: a record is not an object')
        if not isinstance(record.get('filename'), str):
            sys.exit('prfiles: a record has no file name')
    return records


def names(record):
    """Правило 1: старое и новое имя."""
    new = record['filename']
    old = record.get('previous_filename')
    return (new if old is None else old), new


def diff_of(record):
    """Правило 2: дифф записи одним текстом или None."""
    patch = record.get('patch')
    if not patch:
        return None
    old, new = names(record)
    status = record.get('status')
    old = '/dev/null' if status == 'added' else f'a/{old}'
    new = '/dev/null' if status == 'removed' else f'b/{new}'
    end = '' if patch.endswith('\n') else '\n'
    return f'--- {old}\n+++ {new}\n{patch}{end}'


def to_bytes(text):
    """UTF-8; чужие байты, которые jtbl прочёл как есть, выходят теми же."""
    return text.encode('utf-8', 'surrogateescape')


def count_rows(diff):
    """Правило 3: добавленные, удалённые и изменённые строки, как их ставит ydiff."""
    added = removed = edited = 0
    for part in ydiff.DiffParser(io.BytesIO(to_bytes(diff))).parse():
        for hunk in part._hunks:
            # Номер есть только у настоящей строки, у пустого места его нет.
            for (left, _), (right, _), changed in hunk.mdiff():
                if left and right:
                    edited += bool(changed)
                elif right:
                    added += 1
                elif left:
                    removed += 1
    return added, removed, edited


def jtbl_table(records, columns, truncate):
    """То, что `jtbl` печатает для массива `records`."""
    if columns is None:
        columns = shutil.get_terminal_size().columns
    _, data = jtbl.cli.check_data(records, columns=columns)
    _, table = jtbl.cli.make_table(data=data, truncate=truncate,
                                   columns=columns, table_format='simple')
    return table + '\n'


def main():
    parser = argparse.ArgumentParser(prog='prfiles')
    parser.add_argument('--max', type=int, default=200, metavar='N')
    parser.add_argument('--cols', type=int, metavar='N')
    parser.add_argument('-t', '--truncate', action='store_true')
    parser.add_argument('-u', '--unified', action='store_true')
    parser.add_argument('-w', '--width', type=int, metavar='N')
    args = parser.parse_args()

    overview, shown = [], []
    for record in read_records():
        old, new = names(record)
        diff = diff_of(record)
        if diff is None:
            counts, kind = (None, None, None), 'none'
        else:
            counts = count_rows(diff)
            kind = 'long' if sum(counts) > args.max else 'shown'
        if kind == 'shown':
            shown.append(diff)
        added, removed, edited = counts
        overview.append({
            'file': new if old == new else f'{old} -> {new}',
            'status': record.get('status'),
            'added': added, 'removed': removed, 'edited': edited,
            'diff': kind,
        })

    output = jtbl_table(overview, args.cols, args.truncate)
    if shown:
        output += '\n'
    sys.stdout.buffer.write(to_bytes(output))
    sys.stdout.buffer.flush()  # дальше в тот же вывод пишет ydiff
    if shown:
        command = ['ydiff', '-c', 'always', '-p', 'cat']
        if args.unified:
            command.append('-u')
        if args.width is not None:
            command += ['-w', str(args.width)]
        subprocess.run(command, input=to_bytes(''.join(shown)), check=True)
    return 0 if len(shown) == len(overview) else 3


if __name__ == '__main__':
    sys.exit(main())
