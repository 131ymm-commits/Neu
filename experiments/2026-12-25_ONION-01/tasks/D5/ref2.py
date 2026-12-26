#!/usr/bin/env python3
"""rstbase [--level LEVEL] [--cols=N] [-t] BASELINE.json FILE.rst [FILE.rst ...]

Новые проблемы reStructuredText против сохранённых: известные только считаются,
исчезнувшие — таблицей jtbl.
"""
import argparse
import os
import shutil
import sys

import jtbl.cli
from restructuredtext_lint import lint_file
from restructuredtext_lint.cli import DEFAULT_LEVEL_KEY, LEVEL_MAP


def read_baseline(path):
    """Записи файла так, как jtbl читает стандартный ввод."""
    try:
        with open(path) as file:
            read, records = jtbl.cli.get_json(file.read(), columns=80)
    except (OSError, UnicodeError) as error:
        sys.exit(f'rstbase: {path}: {error}')
    if not read:
        sys.exit(records)
    if not all(isinstance(record, dict) for record in records):
        sys.exit('rstbase: a record is not an object')
    return records


def find_problems(paths, level):
    """Правило 1: один прогон rst-lint на все файлы.

    Роли, заведённые в одном файле, docutils помнит и в следующих — как и сам
    rst-lint; поэтому файлы идут подряд в одном процессе.
    """
    return [{'type': error.type, 'source': error.source,
             'line': error.line, 'message': error.message}
            for path in paths for error in lint_file(path)
            if error.level >= level]


def settle(problems, records):
    """Правило 3: проблемы без записи и записи, которые никому не достались."""
    for same_line in (True, False):
        left = []
        for problem in problems:
            fitting = [
                record for record in records
                if all(record[name] == problem[name]
                       for name in ('source', 'type', 'message'))
                and (not same_line or record['line'] == problem['line'])]
            if fitting:
                # Из равно близких min берёт первую, то есть первую в списке.
                taken = min(fitting, key=lambda record: abs(
                    (record['line'] or 0) - (problem['line'] or 0)))
                records = [record for record in records if record is not taken]
            else:
                left.append(problem)
        problems = left
    return problems, records


def jtbl_table(records, columns, truncate):
    """То, что `jtbl` печатает для массива `records`."""
    if columns is None:
        columns = shutil.get_terminal_size().columns
    _, data = jtbl.cli.check_data(records, columns=columns)
    _, table = jtbl.cli.make_table(data=data, truncate=truncate,
                                   columns=columns, table_format='simple')
    return table + '\n'


def main():
    parser = argparse.ArgumentParser(prog='rstbase')
    parser.add_argument('--level', choices=LEVEL_MAP, default=DEFAULT_LEVEL_KEY)
    parser.add_argument('--cols', type=int, metavar='N')
    parser.add_argument('-t', '--truncate', action='store_true')
    parser.add_argument('baseline', metavar='BASELINE.json')
    parser.add_argument('files', metavar='FILE.rst', nargs='+')
    args = parser.parse_args()

    level = LEVEL_MAP[args.level]
    counting = [record for record in read_baseline(args.baseline)
                if record['source'] in args.files and record['level'] >= level]
    for path in args.files:
        if not os.path.isfile(path):
            sys.exit(f'rstbase: no file {path}')
    problems = find_problems(args.files, level)
    new, fixed = settle(problems, counting)

    output = ''.join('{type} {source}:{line} {message}\n'.format(**problem)
                     for problem in new)
    if fixed:
        table = [{name: record[name]
                  for name in ('source', 'line', 'type', 'message')}
                 for record in fixed]
        output += 'Fixed:\n' + jtbl_table(table, args.cols, args.truncate)
    output += (f'{len(new)} new, {len(problems) - len(new)} known, '
               f'{len(fixed)} fixed\n')
    sys.stdout.buffer.write(output.encode('utf-8', 'surrogateescape'))
    return 2 if new else 0


if __name__ == '__main__':
    sys.exit(main())
