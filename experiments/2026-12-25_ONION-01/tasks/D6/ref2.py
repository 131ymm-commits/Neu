#!/usr/bin/env python3
"""rstpatch [--level LEVEL] [-u] [-w N] < PATCH

Что сломал патч: каждый затронутый .rst проверяется каким был и каким стал,
новые проблемы печатаются под диффом файла.
"""
import argparse
import collections
import json
import os
import re
import sys
import traceback

# Эти модули docutils грузит при первом разборе; загруженные заранее, они
# достаются каждому потомку даром. Состояния разбора в них ещё нет.
import docutils.parsers.rst  # noqa: F401
import docutils.readers.standalone  # noqa: F401
import docutils.writers.pseudoxml  # noqa: F401
import ydiff
from restructuredtext_lint import lint
from restructuredtext_lint.cli import DEFAULT_LEVEL_KEY, LEVEL_MAP

ADDED = 'added'  # место добавленной строки: в прежнем тексте такого нет
END = 'end'  # место проблемы без номера строки или с номером за последней


def path_of(diff):
    """Правило 1: путь файла из строки `+++`.

    Имя не из ASCII git пишет в кавычках, байты — восьмеричными числами;
    это не часть пути.
    """
    name = diff._new_path.removesuffix('\n').removeprefix('+++ ')
    if len(name) > 1 and name[0] == name[-1] == '"':
        name = os.fsdecode(name[1:-1].encode().decode('unicode_escape')
                           .encode('latin1'))
    return name.removeprefix('b/')


def take_back(present, hunks):
    """Правила 2 и 4: прежние строки и место в них каждой нынешней строки."""
    old, origin = [], {}
    done = 0  # сколько нынешних строк пройдено

    def keep(upto):
        nonlocal done
        while done < upto:
            old.append(present[done])
            done += 1
            origin[done] = len(old)

    for hunk in hunks:
        start, length = hunk._new_addr
        # Если новых строк в куске нет, start — номер строки перед ним.
        keep(start - 1 if length else start)
        for mark, line in hunk._hunk_list:
            if mark == '-':
                old.append(line.removesuffix('\n'))
            elif mark == '+':
                done += 1
                origin[done] = ADDED
            else:
                keep(done + 1)
    keep(len(present))
    return old, origin


def lint_alone(text, path, level):
    """Проблемы, которые нашёл бы `rst-lint`, запущенный на одном файле.

    Роль, заведённую директивой `role`, docutils помнит до конца процесса.
    Поэтому каждый текст проверяет свой потомок: его docutils ещё ничего не
    разбирал. Возвращает четвёрки: тип, источник, строка, сообщение.
    """
    text = re.sub('\r\n?', '\n', text)  # так rst-lint прочёл бы файл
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
        sys.exit(f'rstpatch: rst-lint failed on {path}')
    return [tuple(problem) for problem in json.loads(answer)]


def find_new(present, before, origin, length, path):
    """Правило 5: нынешние проблемы, которых прежний текст не объясняет.

    origin — место каждой нынешней строки в прежнем тексте, length — его длина.
    """
    def locate(problem, places):
        kind, source, line, message = problem
        # Строки включённого файла (директива include) патч этого не сдвигает.
        if source == path:
            line = places.get(line, END)
        return kind, source, line, message

    own = {number: number for number in range(1, length + 1)}
    spare = collections.Counter(locate(problem, own) for problem in before)
    new = []
    for problem in present:
        twin = locate(problem, origin)
        if spare[twin]:
            spare[twin] -= 1
        else:
            new.append(problem)
    return new


def main():
    parser = argparse.ArgumentParser(prog='rstpatch')
    parser.add_argument('--level', choices=LEVEL_MAP, default=DEFAULT_LEVEL_KEY)
    parser.add_argument('-u', '--unified', action='store_true')
    parser.add_argument('-w', '--width', type=int, default=0, metavar='N')
    args = parser.parse_args()
    level = LEVEL_MAP[args.level]

    # Сначала все файлы: если какого-то нет, не печатается ничего.
    checked = []
    for diff in ydiff.DiffParser(sys.stdin.buffer).parse():
        path = path_of(diff)
        if not path.endswith('.rst'):
            continue
        try:
            # Без перевода концов строк: git делит текст только по '\n'.
            with open(path, encoding='utf-8', newline='') as file:
                checked.append((diff, path, file.read()))
        except (OSError, UnicodeError) as error:
            sys.exit(f'rstpatch: {path}: {error}')

    # Те же настройки, что у `ydiff -c always` без других ключей.
    marker = ydiff.DiffMarker(side_by_side=not args.unified, width=args.width,
                              tab_width=8, wrap=True, theme='default')
    output, new_count, old_count = [], 0, 0
    for diff, path, text in checked:
        lines = text.split('\n')
        if not lines[-1]:
            lines.pop()  # после последнего '\n' строки нет
        old_lines, origin = take_back(lines, diff._hunks)
        old_text = ''.join(line + '\n' for line in old_lines)
        present = lint_alone(text, path, level)
        new = find_new(present, lint_alone(old_text, path, level),
                       origin, len(old_lines), path)
        new_count += len(new)
        old_count += len(present) - len(new)
        if new:
            output += marker.markup(diff)
            output += [f'{kind} {source}:{line} {message}\n'
                       for kind, source, line, message in new]
            output.append('\n')
    output.append(f'{new_count} new, {old_count} old\n')
    sys.stdout.buffer.write(''.join(output).encode('utf-8', 'surrogateescape'))
    return 2 if new_count else 0


if __name__ == '__main__':
    sys.exit(main())
