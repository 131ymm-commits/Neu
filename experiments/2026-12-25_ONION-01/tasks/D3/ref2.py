#!/usr/bin/env python3
"""csvrst [--level LEVEL] [-p N] [-d DELIM] FILE.csv [FILE.csv ...]

Проверка reStructuredText в ячейках CSV: таблицы — как у csvtomd, в больных
ячейках сноски, проблемы — под таблицей, строками rst-lint.
"""
import argparse
import csv
import json
import os
import sys
import traceback

import csvtomd
# Эти модули docutils грузит при первом разборе; загруженные заранее, они
# достаются каждому потомку даром. Состояния разбора в них ещё нет.
import docutils.parsers.rst  # noqa: F401
import docutils.readers.standalone  # noqa: F401
import docutils.writers.pseudoxml  # noqa: F401
from restructuredtext_lint import lint
from restructuredtext_lint.cli import DEFAULT_LEVEL_KEY, LEVEL_MAP


def read_table(path, delimiter):
    """Строки файла так, как их читает csvtomd; короткие дополнены."""
    try:
        # csvtomd открывает файл в режиме 'rU', которого нет с Python 3.11;
        # обычный текстовый режим переводит концы строк так же.
        with open(path) as file:
            table = csvtomd.csv_to_table(file, delimiter)
    except (OSError, UnicodeError, csv.Error) as error:
        sys.exit(f'csvrst: {path}: {error}')
    if not table:
        sys.exit(f'csvrst: {path} is empty')
    return csvtomd.normalize_cols(table)


def lint_alone(text, path, level):
    """Проблемы, которые нашёл бы `rst-lint`, запущенный на одном файле.

    Роль, заведённую директивой `role`, docutils помнит до конца процесса.
    Поэтому каждый текст проверяет свой потомок: его docutils ещё ничего не
    разбирал. Возвращает четвёрки: тип, источник, строка, сообщение.
    """
    source, sink = os.pipe()
    if os.fork() == 0:
        try:
            problems = [(error.type, error.source, error.line, error.message)
                        for error in lint(text, path) if error.level >= level]
            with open(sink, 'w') as pipe:
                json.dump(problems, pipe)
            os._exit(0)
        except BaseException:
            traceback.print_exc()
            os._exit(1)
    os.close(sink)
    with open(source) as pipe:
        answer = pipe.read()
    if os.wait()[1]:
        sys.exit(f'csvrst: rst-lint failed on {path}')
    return json.loads(answer)


def annotate(path, table, level, number):
    """Правила 1–4: ячейки для печати и строки сносок, номера — после number."""
    shown, notes = [], []
    for r, row in enumerate(table, 1):
        shown.append([])
        for c, cell in enumerate(row, 1):
            marks = ''
            for problem in lint_alone(cell, f'{path}[{r},{c}]', level):
                kind, source, line, message = problem
                message = message.replace('\n', '<br>')
                number += 1
                marks += f'[^{number}]'
                notes.append(f'[^{number}]: {kind} {source}:{line} {message}')
            cell = cell.replace('|', r'\|').replace('\n', '<br>')
            shown[-1].append(cell + marks)
    return shown, notes, number


def main():
    parser = argparse.ArgumentParser(prog='csvrst')
    parser.add_argument('--level', choices=LEVEL_MAP, default=DEFAULT_LEVEL_KEY)
    parser.add_argument('-p', '--padding', type=csvtomd.check_negative,
                        default=csvtomd.DEFAULT_PADDING)
    parser.add_argument('-d', '--delimiter', default=',')
    parser.add_argument('files', metavar='FILE.csv', nargs='+')
    args = parser.parse_args()

    # Сначала все файлы: если какого-то нет, не печатается ничего.
    tables = [(path, read_table(path, args.delimiter)) for path in args.files]
    parts, number = [], 0
    for path, table in tables:
        shown, notes, number = annotate(
            path, table, LEVEL_MAP[args.level], number)
        if len(tables) > 1:
            parts.append(path)
        parts.append(csvtomd.md_table(shown, padding=args.padding))
        if notes:
            parts.append('\n'.join(notes))
    # Имя файла, таблицу, сноски и следующий файл разделяет одна пустая строка.
    output = '\n\n'.join(parts) + '\n'
    sys.stdout.buffer.write(output.encode('utf-8', 'surrogateescape'))
    return 2 if number else 0


if __name__ == '__main__':
    sys.exit(main())
